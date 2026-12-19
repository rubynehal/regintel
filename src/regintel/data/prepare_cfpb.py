"""
Build a balanced CFPB complaint-narrative dataset for the Day 9 classifier.

The CFPB stopped publishing complaint narratives on Aug 14, 2026, so current downloads have no
narrative column. This uses a public pre-change snapshot (Parquet on Hugging Face) that still
has them. Previously published narratives are public domain (CFPB, FOIA statement).

Output: data/processed/cfpb_complaints.parquet

Run from the repo root:
  python -m regintel.data.prepare_cfpb
"""
import re
import sys
from pathlib import Path

import duckdb

SRC = "hf://datasets/Mouwiya/cfpb-consumer-complaints/**/*.parquet"
OUT = Path("data/processed/cfpb_complaints.parquet")
MIN_DATE = "2024-01-01"
PER_PRODUCT = 30_000            # cap per product, for balanced classes
PRODUCTS = [
    "Credit card",
    "Checking or savings account",
    "Debt collection",
    "Payday loan, title loan, personal loan, or advance loan",
    "Money transfer, virtual currency, or money service",
]
NEEDED = ["complaint_id", "date_received", "product", "sub_product", "issue", "sub_issue",
          "consumer_complaint_narrative", "company", "state"]


def norm(name: str) -> str:
    """'Consumer complaint narrative' / 'consumer_complaint_narrative' -> same key."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_").replace("timely_response", "timely")


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    src = f"read_parquet('{SRC}', union_by_name = true)"

    cols = {norm(r[0]): r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()}
    missing = [c for c in NEEDED if c not in cols]
    if missing:
        print("Missing columns:", missing, "\nColumns found:", list(cols.values()))
        sys.exit(1)
    c = {k: f'"{cols[k]}"' for k in NEEDED}          # quoted real column names

    products = ", ".join(f"'{p}'" for p in PRODUCTS)
    date_expr = (f"coalesce(try_cast({c['date_received']} AS DATE),"
                 f" CAST(try_strptime(CAST({c['date_received']} AS VARCHAR), '%m/%d/%Y') AS DATE))")
    print("Reading the snapshot from Hugging Face (first run downloads the needed data)...")
    con.execute(f"""
        CREATE TABLE cfpb AS
        WITH base AS (
            SELECT CAST({c['complaint_id']} AS VARCHAR) AS complaint_id,
                   {date_expr} AS date_received,
                   {c['product']} AS product, {c['sub_product']} AS sub_product,
                   {c['issue']} AS issue, {c['sub_issue']} AS sub_issue,
                   {c['consumer_complaint_narrative']} AS narrative,
                   {c['company']} AS company, {c['state']} AS state
            FROM {src}
            WHERE {c['product']} IN ({products})
              AND {c['consumer_complaint_narrative']} IS NOT NULL
              AND length({c['consumer_complaint_narrative']}) >= 50
        ),
        recent AS (SELECT * FROM base WHERE date_received >= DATE '{MIN_DATE}'),
        ranked AS (
            SELECT *, row_number() OVER (PARTITION BY product ORDER BY hash(complaint_id)) AS rn
            FROM recent
        )
        SELECT * EXCLUDE (rn) FROM ranked WHERE rn <= {PER_PRODUCT}
    """)
    con.execute(f"COPY cfpb TO '{OUT.as_posix()}' (FORMAT parquet)")

    print(f"\nWrote {OUT}\n")
    print(con.execute("""SELECT count(*) AS rows, min(date_received) AS first, max(date_received) AS last,
                                median(length(narrative)) AS median_chars FROM cfpb""").df().to_string(index=False))
    print("\nRows by product:")
    print(con.execute("SELECT product, count(*) AS n FROM cfpb GROUP BY 1 ORDER BY 2 DESC").df().to_string(index=False))
    print("\nTop 10 issues:")
    print(con.execute("SELECT issue, count(*) AS n FROM cfpb GROUP BY 1 ORDER BY 2 DESC LIMIT 10").df().to_string(index=False))


if __name__ == "__main__":
    main()