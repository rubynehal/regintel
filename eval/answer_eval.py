"""Evaluate grounded answers (Day 6).

Run:
    python eval\\answer_eval.py                 # gold (38) + refusal (10) questions
    python eval\\answer_eval.py --limit 10      # first 10 of each set (to stay inside free limits)

Answers are cached (data/cache/llm), so re-running continues where it stopped and costs nothing
for questions already answered.

Metrics
  gold:     answered rate, citation accuracy (a cited chunk is a correct gold paragraph),
            retrieval ceiling (a correct paragraph was among the sources at all),
            invalid citations, sentences dropped for having no source,
            answers with numbers not in that sentence's cited sources
  refusal:  correct refusals on questions the corpus cannot answer
Writes eval/results/answer_eval.md and eval/results/answers.jsonl (for reading by hand).
"""
import argparse
import json
from pathlib import Path

from regintel.llm.client import LLM
from regintel.rag.answer import answer
from regintel.rag.retrieve import get_retriever


def load(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def matches(src, doc, para):
    if src["doc_id"] != doc:
        return False
    got = str(src.get("para") or "")
    return para == "" or got == para or got.startswith(para + ".") or got.startswith(para + "(")


def correct(src, q):
    return any(matches(src, a["doc_id"], str(a.get("para", ""))) for a in q["answers"])


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "0/0"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="only the first N questions of each set")
    ap.add_argument("-k", type=int, default=6)
    ap.add_argument("--rerank", action="store_true")
    args = ap.parse_args()

    gold = load("eval/gold.jsonl")[: args.limit]
    refusal = load("eval/refusal_questions.jsonl")[: args.limit]
    llm, ret = LLM(), get_retriever()
    rows = []

    for q in gold + refusal:
        r = answer(q["question"], k=args.k, rerank=args.rerank, llm=llm, retriever=ret)
        is_gold = "answers" in q
        row = {"id": q["id"], "set": "gold" if is_gold else "refusal", **r}
        if is_gold:
            row["cite_correct"] = any(correct(c, q) for c in r["citations"])
            row["in_sources"] = any(correct(s, q) for s in r["sources"])
        rows.append(row)
        flag = "REFUSED" if r["refused"] else ("ok" if row.get("cite_correct", True) else "wrong cite")
        print(f"{q['id']}: {flag}")

    g = [r for r in rows if r["set"] == "gold"]
    rf = [r for r in rows if r["set"] == "refusal"]
    answered = [r for r in g if not r["refused"]]
    ceiling = [r for r in g if r["in_sources"]]

    out = [f"# Answer evaluation ({llm.model}, k={args.k}{', rerank' if args.rerank else ''})", "",
           "## Gold questions (answerable)", "",
           "| Metric | Result |", "|---|---|",
           f"| Answered (not refused) | {pct(len(answered), len(g))} |",
           f"| Correct paragraph among the sources (retrieval ceiling) | {pct(len(ceiling), len(g))} |",
           f"| Cites a correct paragraph | {pct(sum(r['cite_correct'] for r in g), len(g))} |",
           f"| Cites a correct paragraph, when it was in the sources | "
           f"{pct(sum(r['cite_correct'] for r in ceiling), len(ceiling))} |",
           f"| Answers with invalid citation labels | {pct(sum(bool(r['invalid_citations']) for r in g), len(g))} |",
           f"| Answers where an uncited sentence was dropped | {pct(sum(r.get('dropped_sentences', 0) > 0 for r in answered), len(answered))} |",
           f"| Answers with numbers not in cited sources | {pct(sum(bool(r['unsupported_numbers']) for r in answered), len(answered))} |",
           f"| JSON parse errors | {sum(r['parse_error'] for r in rows)} |",
           "", "## Out-of-scope questions (should refuse)", "",
           f"Correct refusals: **{pct(sum(r['refused'] for r in rf), len(rf))}**", ""]

    def listing(title, items, fmt):
        if items:
            out.extend([f"### {title}", ""] + [fmt(r) for r in items] + [""])

    listing("Gold questions refused", [r for r in g if r["refused"]],
            lambda r: f"- {r['id']}: {r['refusal_reason']} (correct para in sources: {r['in_sources']})")
    listing("Gold answers citing the wrong paragraph", [r for r in answered if not r["cite_correct"]],
            lambda r: f"- {r['id']}: cited {[c['doc_id'] + ' ' + str(c['para']) for c in r['citations']]}"
                      f" (correct para in sources: {r['in_sources']})")
    listing("Answers where an uncited sentence was dropped",
            [r for r in answered if r.get("dropped_sentences", 0) > 0],
            lambda r: f"- {r['id']}: {r['dropped_sentences']} sentence(s) dropped")
    listing("Answers with unsupported numbers", [r for r in answered if r["unsupported_numbers"]],
            lambda r: f"- {r['id']}: {r['unsupported_numbers']}")
    listing("Out-of-scope questions answered instead of refused", [r for r in rf if not r["refused"]],
            lambda r: f"- {r['id']}: {r['answer'][:120]}")

    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/answer_eval.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    with open("eval/results/answers.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("\n" + "\n".join(out))
    print(f"Real LLM calls this run: {llm.calls} (the rest came from the cache)")
    print("Wrote eval/results/answer_eval.md and eval/results/answers.jsonl")


if __name__ == "__main__":
    main()
