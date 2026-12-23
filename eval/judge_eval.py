"""Evaluate the LLM judge on the Day 6 answers, against my manual review (Day 9).

Manual review of the 37 answered gold questions found 4 answers with a sentence that changes the
meaning of its source (G09, G16, G18, G36: "overstated") and 1 omission (G26, excluded: a
per-sentence judge can't see what is missing). All other answers are labelled faithful.
The judge is a different model from the one that wrote the answers (LLM_JUDGE_MODEL).

Run:  python eval\\judge_eval.py            (about 37 calls on the judge model; cached)
Writes eval/results/judge_eval.md.
"""
import json
from pathlib import Path

from regintel.guard.judge import JUDGE_MODEL, judge_sentences, make_judge_llm, split_cited_sentences

ANSWERS = "eval/results/answers.jsonl"
CHUNKS = "data/processed/chunks.jsonl"
LABELS = "eval/faithfulness_labels.jsonl"


def main():
    labels = {r["id"]: r for r in map(json.loads, open(LABELS, encoding="utf-8"))}
    rows = [r for r in map(json.loads, open(ANSWERS, encoding="utf-8"))
            if r["set"] == "gold" and not r["refused"]]
    needed = {s["chunk_id"] for r in rows for s in r["sources"]}
    chunk_text = {}
    for line in open(CHUNKS, encoding="utf-8"):
        c = json.loads(line)
        if c["chunk_id"] in needed:
            chunk_text[c["chunk_id"]] = c["text"]

    llm = make_judge_llm()
    results, stopped = [], None
    for r in rows:
        texts = {s["label"]: chunk_text.get(s["chunk_id"], "") for s in r["sources"]}
        try:
            verdicts = judge_sentences(r["question"], split_cited_sentences(r["answer"]), texts, llm)
        except RuntimeError as e:                                  # rate limit after retries
            stopped = r["id"]
            print(f"Stopped at {r['id']}: {str(e)[:200]}")
            break
        label = labels.get(r["id"], {}).get("label", "faithful")
        flagged = [v for v in verdicts if v["verdict"] != "supported"]
        results.append({"id": r["id"], "label": label, "flagged": flagged, "n": len(verdicts)})
        print(f"{r['id']}: {'FLAGGED' if flagged else 'ok'}  (label: {label})")

    scored = [x for x in results if x["label"] != "omission"]
    tp = sum(1 for x in scored if x["label"] != "faithful" and x["flagged"])
    fn = [x for x in scored if x["label"] != "faithful" and not x["flagged"]]
    fp = [x for x in scored if x["label"] == "faithful" and x["flagged"]]
    tn = len(scored) - tp - len(fn) - len(fp)
    precision = tp / (tp + len(fp)) if tp + len(fp) else 0.0
    recall = tp / (tp + len(fn)) if tp + len(fn) else 0.0

    out = [f"# LLM judge evaluation (judge: {JUDGE_MODEL})", "",
           f"Answers judged: {len(results)} of {len(rows)} (G26 omission excluded from scoring)", "",
           f"| Caught (of {tp + len(fn)} known problems) | Missed | False flags (on faithful answers) | Correctly passed | Precision | Recall |",
           "|---|---|---|---|---|---|",
           f"| {tp} | {len(fn)} | {len(fp)} | {tn} | {precision:.2f} | {recall:.2f} |", ""]
    for title, items in [("Caught", [x for x in scored if x["label"] != "faithful" and x["flagged"]]),
                         ("Missed", fn), ("False flags: read these, the review may have missed something", fp)]:
        if items:
            out += [f"## {title}", ""]
            for x in items:
                note = labels.get(x["id"], {}).get("note", "")
                out.append(f"- **{x['id']}** ({x['label']}{': ' + note if note else ''})")
                out += [f"  - [{v['verdict']}] \"{v['text'][:160]}\" – {v['reason']}" for v in x["flagged"]]
            out.append("")
    if stopped:
        out.append(f"Stopped early at {stopped} (rate limit); re-run to continue from the cache.")

    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/judge_eval.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n" + "\n".join(out))
    print(f"Real judge calls this run: {llm.calls}")


if __name__ == "__main__":
    main()
