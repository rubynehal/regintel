"""
Evaluate retrieval configurations on a question set.

Run from the repo root:
  python eval/evaluate.py                 # gold set
  python eval/evaluate.py --set smoke     # smoke set
"""
import argparse
import csv
import json
import time
from pathlib import Path

from smoke_retrieval import is_hit
from regintel.rag.retrieve import get_retriever, route_query

K = 5
CONFIGS = [
    ("vector only",                 dict(mode="vector", route=False, prefer_main=False)),
    ("hybrid + routing (Day 4)",    dict(mode="hybrid", route=True, prefer_main=True)),
    ("+ glossary",                  dict(mode="hybrid", route=True, prefer_main=True, expand=True)),
    ("+ glossary + rerank",         dict(mode="hybrid", route=True, prefer_main=True, expand=True, rerank=True)),
    ("vector + rerank (no hybrid)", dict(mode="vector", route=False, prefer_main=False, rerank=True)),
]
SETS = {"gold": "eval/gold.jsonl", "smoke": "eval/smoke_questions.jsonl"}


def metrics(ranks):
    n = len(ranks)
    return (sum(r == 1 for r in ranks), sum(r is not None and r <= 3 for r in ranks),
            sum(r is not None for r in ranks), sum(1 / r for r in ranks if r) / n, n)


def fmt(m):
    h1, h3, h5, mrr, n = m
    return f"{h1}/{n} | {h3}/{n} | {h5}/{n} | {mrr:.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=SETS, default="gold")
    args = ap.parse_args()
    qs = [json.loads(l) for l in open(SETS[args.set], encoding="utf-8") if l.strip()]
    for q in qs:
        q.setdefault("issuer", "RBI" if (q.get("answers") or [q])[0]["doc_id"].startswith("rbi") else "SEBI")
    r = get_retriever()
    r.search("warm up", k=1, rerank=True)          # load models before timing

    lines = [f"# Retrieval evaluation: {args.set} set ({len(qs)} questions)", "",
             "| Configuration | Hit@1 | Hit@3 | Hit@5 | MRR | ms/query |", "|---|---|---|---|---|---|"]
    per_q = {q["id"]: {"question": q["question"], "issuer": q["issuer"], "style": q.get("style", "")} for q in qs}
    by_issuer = {}
    for name, cfg in CONFIGS:
        ranks, t0 = [], time.time()
        for q in qs:
            hits = r.search(q["question"], k=K, **cfg)
            rank = next((i for i, h in enumerate(hits, start=1) if is_hit(h, q)), None)
            ranks.append(rank)
            per_q[q["id"]][name] = rank or ""
        ms = 1000 * (time.time() - t0) / len(qs)
        lines.append(f"| {name} | {fmt(metrics(ranks))} | {ms:.0f} |")
        by_issuer[name] = {iss: metrics([rk for rk, q in zip(ranks, qs) if q["issuer"] == iss])
                           for iss in ("RBI", "SEBI")}

    lines += ["", "## By regulator (Hit@1 | Hit@3 | Hit@5 | MRR)", "",
              "| Configuration | RBI | SEBI |", "|---|---|---|"]
    lines += [f"| {name} | {fmt(v['RBI'])} | {fmt(v['SEBI'])} |" for name, v in by_issuer.items()]

    routes = [(route_query(q["question"]), q["issuer"]) for q in qs]
    correct = sum(p == t for p, t in routes)
    both = sum(p is None for p, _ in routes)
    wrong = sum(p is not None and p != t for p, t in routes)
    lines += ["", "## Router", "",
              f"Correct {correct}/{len(qs)} · searched both {both}/{len(qs)} · **wrong {wrong}/{len(qs)}** "
              "(a wrong route removes the answer from the search)"]
    for (p, t), q in zip(routes, qs):
        if p is not None and p != t:
            lines.append(f"- {q['id']}: routed {p}, answer is {t}: {q['question']}")

    report = "\n".join(lines)
    print(report)
    out = Path(f"eval/results/{args.set}_evaluation.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report + "\n", encoding="utf-8")
    with open(f"eval/results/{args.set}_ranks.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "issuer", "style", "question"] + [n for n, _ in CONFIGS])
        w.writeheader()
        for qid, row in per_q.items():
            w.writerow({"id": qid, **row})
    print(f"\nSaved {out} and eval/results/{args.set}_ranks.csv")


if __name__ == "__main__":
    main()