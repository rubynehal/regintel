"""
Compare retrieval configurations on the smoke questions and save a markdown table.

Run from the repo root:
  python eval/compare_retrieval.py
"""
import json
from pathlib import Path

from smoke_retrieval import is_hit
from regintel.rag.retrieve import get_retriever

K = 5
CONFIGS = [
    ("vector only",             dict(mode="vector", route=False, prefer_main=False)),
    ("BM25 only",               dict(mode="bm25",   route=False, prefer_main=False)),
    ("hybrid (RRF)",            dict(mode="hybrid", route=False, prefer_main=False)),
    ("hybrid + routing",        dict(mode="hybrid", route=True,  prefer_main=False)),
    ("hybrid + routing + main", dict(mode="hybrid", route=True,  prefer_main=True)),
]
OUT = Path("eval/results/retrieval_comparison.md")


def main():
    qs = [json.loads(l) for l in open("eval/smoke_questions.jsonl", encoding="utf-8") if l.strip()]
    r = get_retriever()
    summary, ranks = [], {q["id"]: {} for q in qs}
    for name, cfg in CONFIGS:
        h1 = h5 = 0
        rr = 0.0
        for q in qs:
            hits = r.search(q["question"], k=K, expand=False, **cfg)
            rank = next((i for i, h in enumerate(hits, start=1) if is_hit(h, q)), None)
            ranks[q["id"]][name] = rank
            h1 += rank == 1
            h5 += rank is not None
            rr += 1 / rank if rank else 0
        summary.append((name, h1, h5, rr / len(qs)))

    n = len(qs)
    lines = ["| Configuration | Hit@1 | Hit@5 | MRR |", "|---|---|---|---|"]
    lines += [f"| {name} | {h1}/{n} | {h5}/{n} | {mrr:.2f} |" for name, h1, h5, mrr in summary]
    lines += ["", "Rank of the first correct chunk per question (- = not in top 5):", "",
              "| Q | " + " | ".join(name for name, _ in CONFIGS) + " |",
              "|---|" + "---|" * len(CONFIGS)]
    for q in qs:
        lines.append(f"| {q['id']} | " + " | ".join(str(ranks[q['id']][name] or "-") for name, _ in CONFIGS) + " |")
    table = "\n".join(lines)
    print(table)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(table + "\n", encoding="utf-8")
    print(f"\nSaved {OUT}")


if __name__ == "__main__":
    main()