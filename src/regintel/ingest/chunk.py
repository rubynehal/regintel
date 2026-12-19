"""
Split parsed pages into rule-sized chunks with citations.

Input : data/processed/pages.jsonl
Output: data/processed/chunks.jsonl  (one JSON object per chunk)

Run from the repo root:
  python -m regintel.ingest.chunk
"""
import json
import re
from collections import defaultdict
from pathlib import Path

PAGES = Path("data/processed/pages.jsonl")
OUT = Path("data/processed/chunks.jsonl")
MIN_CHARS = 200      # smaller pieces are merged into the next chunk
MAX_CHARS = 1500     # larger pieces are split at sub-clauses (~350-400 tokens)
META = ["doc_id", "issuer", "doc_type", "regulated_entity", "topic", "title",
        "issue_date", "updated_on", "url"]

TOP_RE = re.compile(r"^(\d{1,3})\.\s+(\S.*)$")                               # RBI "42. Updation ..."
MULTI_RE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){1,6})\.?(?:\s+(\S.*))?$")     # SEBI "4.66.4.1 ...", "7.19.3. ..."
STARTS_LIKE_TEXT = re.compile(r"^[A-Z(\"'‘“]")
CHAPTER_RE = re.compile(r"^chapter\s+[ivxlc\d]+\b", re.I)
SECTION_RE = re.compile(r"^[A-H](?:\.\d{1,2})?\.?\s+[A-Z][^.]{2,80}$")       # "D. Risk Management", "F.1 Enhanced ..."
ANNEX_RE = re.compile(r"^(annex(?:ure)?|appendix|schedule|format)\s*[-–:]?\s*([A-Z]|[IVXL]+|\d{1,3})\b", re.I)
SUBCLAUSE_RE = re.compile(r"^(\(\d{1,2}\)|\([a-z]\)|\([ivxl]+\)|[a-z]\))\s")
MARKER_ONLY_RE = re.compile(r"^(\(\d{1,2}\)|\([a-z]{1,4}\)|[a-z]\)|\d{1,3}(?:\.\d{1,3})*\.?)$", re.I)
FOOTNOTE_GLUE_RE = re.compile(r"\b([A-Za-z]*[a-z]{3})(\d{1,3})\b")          # "Institutions216"
TOC_LINE_RE = re.compile(r"(\.{5,}|…{2,})\s*\d*\s*$")


# ---------- small, testable helpers ----------

def strip_footnotes(line: str) -> str:
    return FOOTNOTE_GLUE_RE.sub(r"\1", line)


def boundary(line: str):
    """Paragraph number if this line starts a new numbered paragraph, else None."""
    m = MULTI_RE.match(line)
    if m and (m.group(2) is None or STARTS_LIKE_TEXT.match(m.group(2))):
        return m.group(1)
    m = TOP_RE.match(line)
    if m and STARTS_LIKE_TEXT.match(m.group(2)):
        return m.group(1)
    return None


def is_toc(text: str) -> bool:
    return sum(bool(TOC_LINE_RE.search(l)) for l in text.splitlines()) >= 5


def annex_heading(text: str) -> bool:
    lines = [l.strip() for l in text.splitlines() if l.strip()][:4]
    return any(len(l) <= 80 and ANNEX_RE.match(l) for l in lines)


def rejoin_markers(items):
    """Join a marker alone on a line ('(a)', '7.19.3.') with the line after it. items: (text, page, part)."""
    out, i = [], 0
    while i < len(items):
        text, page, part = items[i]
        if MARKER_ONLY_RE.match(text) and i + 1 < len(items):
            out.append((f"{text} {items[i + 1][0]}", page, part))
            i += 2
        else:
            out.append(items[i])
            i += 1
    return out


def joined_len(lines) -> int:
    return len("\n".join(t for t, _ in lines))


def split_long(lines, max_chars: int = MAX_CHARS):
    """Split (text, page) lines into pieces <= max_chars, preferring sub-clause starts."""
    blocks, cur = [], []
    for item in lines:
        if cur and SUBCLAUSE_RE.match(item[0]):
            blocks.append(cur)
            cur = []
        cur.append(item)
    if cur:
        blocks.append(cur)

    units = []
    for b in blocks:
        if joined_len(b) <= max_chars:
            units.append(b)
            continue
        part = []
        for item in b:
            if part and joined_len(part + [item]) > max_chars:
                units.append(part)
                part = []
            part.append(item)
        if part:
            units.append(part)

    pieces, cur = [], []
    for u in units:
        if cur and joined_len(cur + u) > max_chars:
            pieces.append(cur)
            cur = []
        cur = cur + u
    if cur:
        pieces.append(cur)
    return pieces


# ---------- per-document chunking ----------

def segment_doc(pages):
    """Turn one document's pages into numbered segments with chapter/section context."""
    n_pages, items, toc_skipped, annex_from = len(pages), [], 0, None
    for idx, p in enumerate(pages):
        if is_toc(p["text"]):
            toc_skipped += 1
            continue
        part = p.get("part", "main")
        if part == "main":
            if annex_from is not None:
                part = "annex"
            elif annex_heading(p["text"]):
                part = "annex"
                if idx >= 0.6 * n_pages:      # annexes at the end: everything after is annex
                    annex_from = idx
        for line in p["text"].splitlines():
            line = strip_footnotes(line.strip())
            if line:
                items.append((line, p["page"], part))
    items = rejoin_markers(items)

    segs, cur = [], None
    chapter = section = ""

    def close():
        nonlocal cur
        if cur and cur["lines"]:
            segs.append(cur)
        cur = None

    for text, page, part in items:
        if cur and cur["part"] != part:
            close()
        num = None
        if CHAPTER_RE.match(text) and len(text) <= 120:
            close()
            chapter, section = text[:100], ""
        elif SECTION_RE.match(text) or (len(text) <= 80 and ANNEX_RE.match(text)):
            close()
            section = text[:100]
        else:
            num = boundary(text)
            if num is not None:
                close()
        if cur is None:
            cur = {"para": num or "", "paras": [num] if num else [], "part": part,
                   "chapter": chapter, "section": section, "lines": []}
        cur["lines"].append((text, page))
    close()
    return segs, toc_skipped


def merge_small(segs):
    out, carry = [], None
    for s in segs:
        if carry is not None:
            if carry["part"] == s["part"] and joined_len(carry["lines"]) + joined_len(s["lines"]) <= MAX_CHARS:
                s = {**s, "para": carry["para"] or s["para"], "paras": carry["paras"] + s["paras"],
                     "lines": carry["lines"] + s["lines"]}
            else:
                out.append(carry)
            carry = None
        if joined_len(s["lines"]) < MIN_CHARS:
            carry = s
        else:
            out.append(s)
    if carry is not None:
        out.append(carry)
    return out


def main():
    by_doc = defaultdict(list)
    for line in PAGES.open(encoding="utf-8"):
        p = json.loads(line)
        by_doc[p["doc_id"]].append(p)

    chunks, total_toc = [], 0
    print(f"{'doc_id':<24}{'pages':>6}{'chunks':>8}{'avg':>7}{'max':>7}{'with para':>11}{'annex/format':>14}")
    for doc_id, pages in by_doc.items():
        pages.sort(key=lambda p: p["page"])
        meta = {k: pages[0].get(k, "") for k in META}
        segs, toc = segment_doc(pages)
        total_toc += toc
        doc_chunks = []
        for seg in merge_small(segs):
            pieces = split_long(seg["lines"]) if joined_len(seg["lines"]) > MAX_CHARS else [seg["lines"]]
            crumb = " › ".join(x for x in [seg["chapter"], seg["section"]] if x)
            for i, piece in enumerate(pieces, start=1):
                body = "\n".join(t for t, _ in piece)
                pages_in = [pg for _, pg in piece]
                header = [f"{meta['issuer']} {meta['doc_type']}: {meta['title']}"]
                if crumb:
                    header.append(crumb)
                if seg["para"]:
                    header.append(f"Para {seg['para']}")
                doc_chunks.append({
                    **meta,
                    "chunk_id": f"{doc_id}:{len(doc_chunks) + 1:05d}",
                    "para": seg["para"],
                    "paras": ", ".join(dict.fromkeys(seg["paras"])),
                    "piece": i, "pieces": len(pieces),
                    "part": seg["part"], "breadcrumb": crumb,
                    "page_start": min(pages_in), "page_end": max(pages_in),
                    "text": body,
                    "embed_text": "\n".join(header) + "\n\n" + body,
                    "n_chars": len(body),
                })
        sizes = [c["n_chars"] for c in doc_chunks]
        with_para = sum(bool(c["para"]) for c in doc_chunks)
        other = sum(c["part"] != "main" for c in doc_chunks)
        print(f"{doc_id:<24}{len(pages):>6}{len(doc_chunks):>8}{sum(sizes) // len(sizes):>7}{max(sizes):>7}"
              f"{100 * with_para // len(doc_chunks):>10}%{other:>14}")
        chunks.extend(doc_chunks)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    sizes = sorted(c["n_chars"] for c in chunks)
    pct = lambda q: sizes[int(q * (len(sizes) - 1))]
    print(f"\nWrote {len(chunks):,} chunks -> {OUT}")
    print(f"TOC pages skipped: {total_toc}")
    print(f"Chunk size (chars): p10 {pct(.1)}, median {pct(.5)}, p90 {pct(.9)}, max {sizes[-1]}")
    print(f"Over {MAX_CHARS} chars: {sum(s > MAX_CHARS for s in sizes)}")


if __name__ == "__main__":
    main()