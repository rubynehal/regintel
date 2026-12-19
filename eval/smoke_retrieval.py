"""
Retrieval smoke test: is the right document/paragraph in the top 5?

Run from the repo root:
  python eval/smoke_retrieval.py
"""
import json

from regintel.rag.search import search

K = 5


def is_hit(hit, q):
    if hit["doc_id"] != q["doc_id"]:
        return False
    if not q["para"]:
        return True
    paras = [p.strip() for p in (hit.get("paras") or "").split(",") if p.strip()] + [hit["para"]]
    return any(p == q["para"] or p.startswith(q["para"] + ".") for p in paras)


def main():
    qs = [json.loads(l) for l in open("eval/smoke_questions.jsonl", encoding="utf-8") if l.strip()]
    hit1 = hitk = 0
    rr = 0.0
    for q in qs:
        hits = search(q["question"], k=K)
        rank = next((i for i, h in enumerate(hits, start=1) if is_hit(h, q)), None)
        hit1 += rank == 1
        hitk += rank is not None
        rr += 1 / rank if rank else 0
        top = hits[0]
        status = f"rank {rank}" if rank else "MISS  "
        print(f"{q['id']}  {status}  expected {q['doc_id']} {q['para'] or '*':<4}  "
              f"top1 {top['doc_id']} {top['para'] or '-'}")
    n = len(qs)
    print(f"\nHit@1 {hit1}/{n}   Hit@{K} {hitk}/{n}   MRR {rr / n:.2f}")


if __name__ == "__main__":
    main()