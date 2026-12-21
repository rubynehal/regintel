"""Print the questions one config misses (answer not in the top k), with its top 3.

Run:
    python eval\\show_misses.py                       # + glossary (fast)
    python eval\\show_misses.py --config rerank       # + glossary + rerank (slow, ~5 min)
    python eval\\show_misses.py --set smoke
"""
import argparse
import json

from regintel.rag.retrieve import get_retriever, route_query

SETS = {"smoke": "eval/smoke_questions.jsonl", "gold": "eval/gold.jsonl"}
CONFIGS = {
    "day4": dict(mode="hybrid", route=True, prefer_main=True, expand=False, rerank=False),
    "glossary": dict(mode="hybrid", route=True, prefer_main=True, expand=True, rerank=False),
    "rerank": dict(mode="hybrid", route=True, prefer_main=True, expand=True, rerank=True),
    "vector": dict(mode="vector", route=False, prefer_main=False, expand=False, rerank=False),
}


def answers(q):
    if q.get("answers"):
        return [(a["doc_id"], str(a.get("para", ""))) for a in q["answers"]]
    return [(q["doc_id"], str(q.get("para", "")))]


def matches(h, doc, para):
    if h.get("doc_id") != doc:
        return False
    got = str(h.get("para", ""))
    return para == "" or got == para or got.startswith(para + ".") or got.startswith(para + "(")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=SETS, default="gold")
    ap.add_argument("--config", choices=CONFIGS, default="glossary")
    ap.add_argument("-k", type=int, default=5)
    args = ap.parse_args()

    qs = [json.loads(l) for l in open(SETS[args.set], encoding="utf-8") if l.strip()]
    ret = get_retriever()
    misses = 0
    for q in qs:
        hits = ret.search(q["question"], k=args.k, **CONFIGS[args.config])
        rank = next((i for i, h in enumerate(hits, 1)
                     if any(matches(h, d, p) for d, p in answers(q))), 0)
        if rank:
            continue
        misses += 1
        exp = ", ".join(f"{d} {p}" for d, p in answers(q))
        top = "\n".join(f"      {i}. {h['doc_id']} para {h.get('para_ref') or h.get('para')}"
                        f"  - {h['text'][:90].replace(chr(10), ' ')}"
                        for i, h in enumerate(hits[:3], 1))
        print(f"\n{q['id']} [{q.get('style', '-')}] routed={route_query(q['question']) or 'both'}")
        print(f"  Q: {q['question']}\n  expected: {exp}\n  top 3:\n{top}")
    print(f"\n{misses}/{len(qs)} missed (not in top {args.k}) for config '{args.config}'")


if __name__ == "__main__":
    main()