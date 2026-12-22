"""Look at the CFPB data before choosing what to predict (Day 8). No model, no API calls."""
import duckdb

P = "data/processed/cfpb_complaints.parquet"


def q(sql):
    return duckdb.sql(sql.replace("{T}", f"'{P}'")).df().to_string(index=False)


print("Rows by product\n", q("SELECT product, count(*) n FROM {T} GROUP BY 1 ORDER BY 2 DESC"), "\n")
print("Distinct issues:", duckdb.sql(f"SELECT count(DISTINCT issue) FROM '{P}'").fetchone()[0], "\n")
print("Top 30 issues\n", q("""SELECT issue, count(*) n, round(100.0 * count(*) / sum(count(*)) OVER (), 1) pct
                              FROM {T} GROUP BY 1 ORDER BY 2 DESC LIMIT 30"""), "\n")
print("Issues per product\n", q("SELECT product, count(DISTINCT issue) issues FROM {T} GROUP BY 1 ORDER BY 2 DESC"), "\n")
print("Complaints by quarter\n", q("""SELECT date_trunc('quarter', CAST(date_received AS DATE)) AS qtr, count(*) n
                                     FROM {T} GROUP BY 1 ORDER BY 1"""), "\n")
print("Exact duplicate narratives:", duckdb.sql(
    f"SELECT count(*) - count(DISTINCT narrative) FROM '{P}'").fetchone()[0])
print("Median narrative length:", duckdb.sql(
    f"SELECT median(length(narrative)) FROM '{P}'").fetchone()[0])