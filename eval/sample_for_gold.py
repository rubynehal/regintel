"""
Sample candidate passages for the gold set (stratified by document, seeded).

Writes eval/gold_candidates.md: read each passage and write one question it answers.

Run from the repo root:
  python eval/sample_for_gold.py
"""
import json
import random
from collections import defaultdict

SEED = 11
PER_DOC = {"rbi_kyc": 5, "rbi_credit_facilities": 4, "rbi_fraud_risk": 3, "rbi_outsourcing": 3,
           "rbi_business_conduct": 4, "rbi_cards": 3, "sebi_mutual_funds": 5,
           "sebi_stock_brokers": 4, "sebi_kyc": 3, "sebi_odr": 3, "sebi_depositories": 4}   # 41
OUT = "eval/gold_candidates.md"


def main():
    chunks = [json.loads(l) for l in open("data/processed/chunks.jsonl", encoding="utf-8")]
    smoke = [json.loads(l) for l in open("eval/smoke_questions.jsonl", encoding="utf-8") if l.strip()]
    used = set()
    for q in smoke:
        for a in q.get("answers") or [{"doc_id": q["doc_id"], "para": q["para"]}]:
            used.add((a["doc_id"], a["para"]))

    pool = defaultdict(dict)                      # doc -> para -> first good chunk
    for c in chunks:
        key = (c["doc_id"], c["para"])
        if (c["part"] == "main" and c["para"] and c["n_chars"] >= 400
                and key not in used and c["para"] not in pool[c["doc_id"]]):
            pool[c["doc_id"]][c["para"]] = c

    rng = random.Random(SEED)
    picked = []
    for doc, n in PER_DOC.items():
        cands = sorted(pool[doc].values(), key=lambda c: c["chunk_id"])
        picked += rng.sample(cands, min(n, len(cands)))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("# Gold-set candidates\n\nWrite ONE question per passage in your own words "
                "(see eval/README.md). Skip a passage if it answers nothing useful.\n\n")
        for i, c in enumerate(picked, start=1):
            f.write(f"## C{i:02d} · {c['doc_id']} · para {c['para_ref'] or c['para']} · "
                    f"p.{c['page_start']} · `{c['chunk_id']}`\n\n")
            f.write(f"_{c['breadcrumb']}_\n\n```text\n{c['text']}\n```\n\n")
    print(f"Wrote {len(picked)} candidates -> {OUT}")


if __name__ == "__main__":
    main()