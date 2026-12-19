"""
Parse the official RBI/SEBI PDFs listed in data/manifest.csv into clean,
page-level text with metadata.

Outputs:
  data/processed/pages.jsonl      one JSON object per kept page
  data/processed/parse_stats.csv  one row per document

Run from the repo root:
  python src/regintel/ingest/parse_pdfs.py
"""
import csv
import json
import re
from collections import Counter
from pathlib import Path

import pymupdf as fitz  # PyMuPDF (new import name)

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")
MANIFEST = Path("data/manifest.csv")

MIN_CHARS = 40        # pages with less text than this are treated as empty
HINDI_RATIO = 0.30    # skip pages where > 30% of letters are Devanagari
REPEAT_SHARE = 0.5    # a line on >= 50% of a document's pages = header/footer

META_FIELDS = ["doc_id", "issuer", "doc_type", "regulated_entity", "topic",
               "title", "issue_date", "updated_on", "url"]

# Web pages printed to PDF (e.g. RBI via Wayback Machine) carry site menus and footers
WEB_JUNK = re.compile(
    r"^(The Wayback Machine.*|Home About Us.*|Search SEARCH|MASTER DIRECTIONS"
    r"|\(\d+ kb\)|Previous Versions|Archives|Back to previous page|Last Updated On.*"
    r"|\d{4}|\d{1,2})$"
)
# SEBI navigation/running titles (e.g. Mutual Funds MC: "Back to Index", "... as on March 20, 2026")
NAV_LINES = re.compile(
    r"(?im)^\s*(Back to .*Index.*"
    r"|(Formats for |Annexures to the )?Master Circular for .+ as on .+)\s*$\n?"
)

def page_part(raw: str) -> str:
    """Which part of the document a page is in, read from SEBI navigation lines before they are removed."""
    if re.search(r"Formats for Master Circular", raw, re.I):
        return "format"
    if re.search(r"Annexures to the Master Circular", raw, re.I):
        return "annex"
    return "main"
# ---------- helpers ----------

def devanagari_ratio(text: str) -> float:
    """Share of letters that are Devanagari (Hindi)."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum("\u0900" <= c <= "\u097F" for c in letters) / len(letters)


def line_key(line: str) -> str:
    """Normalised line used to detect repeated headers/footers (digits ignored)."""
    return re.sub(r"\s+", " ", re.sub(r"\d+", "", line)).strip().lower()


def clean_text(text: str) -> str:
    text = re.sub(r"(?m)^\s*\d{1,3}\s*$\n?", "", text)            # bare page numbers
    text = re.sub(r"(?im)^\s*page \d+ of \d+\s*$\n?", "", text)   # "Page 1 of 29"
    text = NAV_LINES.sub("", text)                                # SEBI navigation lines
    text = text.replace("\u00ad", "")                             # soft hyphens
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)                  # words split across lines
    text = re.sub(r"[ \t]+", " ", text)                           # repeated spaces
    text = re.sub(r"\n{3,}", "\n\n", text)                        # many blank lines
    return text.strip()


def read_pages(path: Path):
    """Return [(page_number, raw_text), ...] with 1-based page numbers."""
    with fitz.open(path) as pdf:
        return [(i, page.get_text("text")) for i, page in enumerate(pdf, start=1)]


def clean_web_print(pages):
    """Remove site navigation/footer lines from browser-printed pages."""
    if not pages or "Wayback Machine" not in pages[0][1]:
        return pages  # a real PDF: leave it alone
    cleaned = []
    for page_no, text in pages:
        if "MORE LINKS" in text:               # site footer: drop it and everything after
            text = text.split("MORE LINKS")[0]
        lines = [l for l in text.splitlines() if not WEB_JUNK.match(l.strip())]
        cleaned.append((page_no, "\n".join(lines)))
    return cleaned


def repeated_lines(pages):
    """Lines that appear on at least REPEAT_SHARE of pages = running header/footer."""
    counts = Counter()
    for _, text in pages:
        keys = {line_key(l) for l in text.splitlines() if l.strip()}
        counts.update(k for k in keys if 0 < len(k) <= 120)
    threshold = max(3, int(len(pages) * REPEAT_SHARE))
    return {k for k, n in counts.items() if n >= threshold}


# ---------- main ----------

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    docs = list(csv.DictReader(MANIFEST.open(encoding="utf-8-sig")))
    print(f"Manifest: {len(docs)} documents\n")

    all_rows, stats = [], []

    for doc in docs:
        path = RAW_DIR / doc["issuer"].strip().lower() / doc["file_name"].strip()
        if not path.exists():
            print(f"MISSING  {path}")
            continue

        pages = clean_web_print(read_pages(path))
        drop = repeated_lines(pages)
        kept = empty = hindi = chars = 0

        for page_no, raw in pages:
            lines = [l for l in raw.splitlines() if line_key(l) not in drop]
            text = clean_text("\n".join(lines))
            if len(text) < MIN_CHARS:
                empty += 1
                continue
            if devanagari_ratio(text) > HINDI_RATIO:
                hindi += 1
                continue
            row = {f: doc.get(f, "").strip() for f in META_FIELDS}
            row.update({"page": page_no, "part": page_part(raw), "text": text})
            all_rows.append(row)
            kept += 1
            chars += len(text)

        stats.append({"doc_id": doc["doc_id"], "pages_total": len(pages),
                      "pages_kept": kept, "pages_empty": empty, "pages_hindi": hindi,
                      "header_footer_lines_removed": len(drop), "chars_kept": chars})
        print(f"OK  {doc['doc_id']:<24} pages {len(pages):>4}  kept {kept:>4}  "
              f"empty {empty:>3}  hindi {hindi:>3}  hdr/ftr {len(drop):>2}  "
              f"chars {chars:>10,}")

    if not stats:
        print("\nNo documents parsed. Check the manifest and file names.")
        return

    with (OUT_DIR / "pages.jsonl").open("w", encoding="utf-8") as f:
        for row in all_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    with (OUT_DIR / "parse_stats.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(stats[0].keys()))
        w.writeheader()
        w.writerows(stats)

    total_chars = sum(s["chars_kept"] for s in stats)
    print(f"\nWrote {len(all_rows):,} pages from {len(stats)} documents "
          f"({total_chars:,} characters, ~{total_chars // 4:,} tokens)")
    print(f"  -> {OUT_DIR / 'pages.jsonl'}")
    print(f"  -> {OUT_DIR / 'parse_stats.csv'}")


if __name__ == "__main__":
    main()