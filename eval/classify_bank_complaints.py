"""Sanity check: what does the CFPB-trained classifier predict for the bank's own complaints? (Day 8/9)

The synthetic complaints have the bank's own categories (e.g. 'billing dispute') but no CFPB issue
labels, so this is not an accuracy score: it shows, per bank category, which CFPB issue the model
picks most often and how consistently. Personal data is masked first. No LLM.
Writes eval/results/bank_complaints_classified.md.
"""
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

from regintel.agent.bank_tools import DB_PATH
from regintel.agent.complaint_tools import PRODUCT_MAP
from regintel.guard.pii import redact
from regintel.ml.predict import classify


def main():
    con = duckdb.connect(DB_PATH, read_only=True)
    rows = con.execute("SELECT product, category, description FROM complaints").fetchall()
    con.close()

    by_cat = defaultdict(Counter)
    for product, category, text in rows:
        top = classify(redact(text)[0], top=1, product=PRODUCT_MAP.get(product))[0]["issue"]
        by_cat[(product, category)][top] += 1

    out = ["# Bank complaints classified by the CFPB-trained model", "",
           "| Bank product | Bank category | n | Most common predicted CFPB issue | Share |",
           "|---|---|---|---|---|"]
    for (product, category), c in sorted(by_cat.items(), key=lambda kv: (kv[0][0], -sum(kv[1].values()))):
        issue, n = c.most_common(1)[0]
        total = sum(c.values())
        out.append(f"| {product} | {category} | {total} | {issue} | {n / total:.0%} |")
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/bank_complaints_classified.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
    print("\nWrote eval/results/bank_complaints_classified.md")


if __name__ == "__main__":
    main()
