"""Quick look at the parsed corpus before designing chunking (Day 3)."""
import json
import random
import re
from collections import Counter

import pandas as pd

rows = [json.loads(l) for l in open("data/processed/pages.jsonl", encoding="utf-8")]
df = pd.DataFrame(rows)
df["chars"] = df["text"].str.len()
pd.set_option("display.width", 140)

# 1. Size per document
print("=== Pages and size per document ===")
summary = (df.groupby(["issuer", "doc_id"])
             .agg(pages=("page", "count"), avg_chars=("chars", "mean"),
                  total_chars=("chars", "sum"))
             .round(0).sort_values("total_chars", ascending=False))
summary["share_%"] = (100 * summary["total_chars"] / summary["total_chars"].sum()).round(1)
print(summary, "\n")

# 2. Shortest pages
print("=== Shortest pages (real content or parsing errors?) ===")
print(df.nsmallest(5, "chars")[["doc_id", "page", "chars"]], "\n")

# 3. How paragraphs are numbered (most common line starts)
patterns = {
    "Chapter X":      r"^Chapter [IVXLC]+",
    "1. / 42.":       r"^\d{1,3}\.\s",
    "1.1 / 4.13":     r"^\d{1,3}\.\d{1,3}",
    "(1) / (12)":     r"^\(\d{1,2}\)",
    "(i) / (iv)":     r"^\([ivxl]+\)",
    "(a) / (b)":      r"^\([a-z]\)",
    "a) / b)":        r"^[a-z]\)",
    "A. / F.1":       r"^[A-Z](\.\d)?\.?\s",
    "Annex / Schedule": r"^(Annex|Annexure|Schedule|Appendix)",
}
counts = Counter()
for text in df["text"]:
    for line in text.splitlines():
        line = line.strip()
        for name, pat in patterns.items():
            if re.match(pat, line):
                counts[name] += 1
print("=== Numbering patterns (line starts) ===")
for name, n in counts.most_common():
    print(f"  {name:<18} {n:>7,}")
print()

# 4. Leftover header/footer check
print("=== Lines still repeated on many pages (should be few) ===")
line_pages = Counter()
for text in df["text"]:
    line_pages.update({l.strip() for l in text.splitlines() if 5 < len(l.strip()) < 100})
for line, n in line_pages.most_common(8):
    print(f"  {n:>5}  {line[:90]}")
print()

# 5. Three random sample pages
random.seed(7)
for row in random.sample(rows, 3):
    print("=" * 100)
    print(f"{row['doc_id']}  |  page {row['page']}  |  {row['title'][:70]}")
    print("-" * 100)
    print(row["text"][:1500])