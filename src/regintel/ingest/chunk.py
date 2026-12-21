"""
Split parsed pages into rule-sized chunks with citations (v2).

Changes from v1: stricter chapter/annex heading detection; sub-clause labels on pieces
(para_ref, e.g. "5(1)(xiv)"); token-aware splitting with the embedding model's tokenizer.

Input : data/processed/pages.jsonl
Output: data/processed/chunks.jsonl

Run from the repo root:
  python -m regintel.ingest.chunk
"""
import json
import re
from collections import defaultdict
from pathlib import Path

from transformers import AutoTokenizer

PAGES = Path("data/processed/pages.jsonl")
OUT = Path("data/processed/chunks.jsonl")
MODEL = "BAAI/bge-small-en-v1.5"
MIN_CHARS = 200      # smaller pieces are merged into the next chunk
MAX_CHARS = 1500     # larger pieces are split at sub-clauses
MAX_TOKENS = 480     # bge-small reads 512 tokens; keep a margin
META = ["doc_id", "issuer", "doc_type", "regulated_entity", "topic", "title",
        "issue_date", "updated_on", "url"]

TOP_RE = re.compile(r"^(\d{1,3})\.\s+(\S.*)$")                               # RBI "42. Updation ..."
MULTI_RE = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){1,6})\.?(?:\s+(\S.*))?$")     # SEBI "4.66.4.1 ...", "7.19.3. ..."
STARTS_LIKE_TEXT = re.compile(r"^[A-Z(\"'‘“]")
CHAPTER_RE = re.compile(r"^chapter\s*[-–]?\s*[ivxlc\d]+\s*[:\-–—]\s*\S.*[^.]$", re.I)   # "Chapter VI – Title"
SECTION_RE = re.compile(r"^[A-H](?:\.\d{1,2})?\.?\s+[A-Z][^.]{2,80}$")       # "D. Risk Management", "F.1 ..."
ANNEX_RE = re.compile(r"^(annex(?:ure)?|appendix|schedule|format)\s*[-–:]?\s*([A-Z]|[IVXL]+|\d{1,3})\b", re.I)
SUBCLAUSE_RE = re.compile(r"^(\(\d{1,2}\)|\([a-z]\)|\([ivxl]+\)|[a-z]\))\s")
L1_RE = re.compile(r"^\((\d{1,2})\)\s")                                      # (1), (12)
L2_RE = re.compile(r"^\(([ivxl]{1,5})\)\s")                                  # (xiv)
L3_RE = re.compile(r"^\(([a-z])\)\s")                                        # (a)                          # (xiv), (a)
MARKER_ONLY_RE = re.compile(r"^(\(\d{1,2}\)|\([a-z]{1,4}\)|[a-z]\)|\d{1,3}(?:\.\d{1,3})*\.?)$", re.I)
FOOTNOTE_GLUE_RE = re.compile(r"\b([A-Za-z]*[a-z]{3})(\d{1,3})\b")          # "Institutions216"
TOC_LINE_RE = re.compile(r"(\.{5,}|…{2,})\s*\d*\s*$")

TOK = AutoTokenizer.from_pretrained(MODEL)
TOK.model_max_length = 1_000_000          # we only count tokens here; silences the length warning


# ---------- small, testable helpers ----------

def strip_footnotes(line: str) -> str:
    line = FOOTNOTE_GLUE_RE.sub(r"\1", line)
    line = re.sub(r"(?<![\d.,])\b\d{1,3}(?=[A-Z][a-z])", "", line)         # "454In case" -> "In case"
    
    return re.sub(r"\)(\d{1,3})(?=\s|$)", ")", line)                         # "(SIF)452" -> "(SIF)"                      # "(SIF)452" -> "(SIF)"


def boundary(line: str):
    """Paragraph number if this line starts a new numbered paragraph, else None."""
    m = MULTI_RE.match(line)
    if m and (m.group(2) is None or STARTS_LIKE_TEXT.match(m.group(2))):
        return m.group(1)
    m = TOP_RE.match(line)
    if m and STARTS_LIKE_TEXT.match(m.group(2)):
        return m.group(1)
    return None


def is_chapter_heading(line: str) -> bool:
    return len(line) <= 120 and bool(CHAPTER_RE.match(line))


def is_toc(text: str) -> bool:
    return sum(bool(TOC_LINE_RE.search(l)) for l in text.splitlines()) >= 5


def annex_heading(text: str) -> bool:
    lines = [l.strip() for l in text.splitlines() if l.strip()][:3]
    return any(len(l) <= 80 and ANNEX_RE.match(l) for l in lines)


def rejoin_markers(items):
    """Join a marker alone on a line ('(a)', '7.19.3.') with the line after it. items: tuples, text first."""
    out, i = [], 0
    while i < len(items):
        if MARKER_ONLY_RE.match(items[i][0]) and i + 1 < len(items):
            out.append((f"{items[i][0]} {items[i + 1][0]}",) + tuple(items[i][1:]))
            i += 2
        else:
            out.append(items[i])
            i += 1
    return out


def clause_refs(lines):
    """Sub-clause label in force at each line, e.g. '(1)(xiv)(e)'. lines: tuples, text first."""
    refs, l1, l2, l3 = [], "", "", ""
    for item in lines:
        text = item[0]
        m1, m2, m3 = L1_RE.match(text), L2_RE.match(text), L3_RE.match(text)
        if m1:
            l1, l2, l3 = f"({m1.group(1)})", "", ""
        elif m3 and l3 and m3.group(1) == chr(ord(l3[1]) + 1):
            l3 = f"({m3.group(1)})"                  # next letter in a list: (h) -> (i)
        elif m2:
            l2, l3 = f"({m2.group(1)})", ""          # roman numeral: (xiv)
        elif m3:
            l3 = f"({m3.group(1)})"                  # letter: (a)
        refs.append(l1 + l2 + l3)
    return refs


def n_tokens(text: str) -> int:
    return len(TOK(text)["input_ids"])


def joined_len(lines) -> int:
    return len("\n".join(item[0] for item in lines))


def split_long(lines, max_chars: int = MAX_CHARS):
    """Split lines (tuples, text first) into pieces <= max_chars, preferring sub-clause starts."""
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


def fit_tokens(piece, header: str, depth: int = 0):
    """Split a piece until header + body fits in MAX_TOKENS (or it is a single line)."""
    body = "\n".join(item[0] for item in piece)
    n = n_tokens(header + "\n\n" + body)
    if n <= MAX_TOKENS or len(piece) == 1 or depth > 6:
        return [piece]
    target = max(200, int(len(body) * MAX_TOKENS / n * 0.9))
    parts = split_long(piece, target)
    if len(parts) == 1:
        mid = len(piece) // 2
        parts = [piece[:mid], piece[mid:]]
    out = []
    for p in parts:
        out.extend(fit_tokens(p, header, depth + 1))
    return out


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
        pos = 0
        for line in p["text"].splitlines():
            line = strip_footnotes(line.strip())
            if line:
                items.append((line, p["page"], part, pos))
                pos += 1
    items = rejoin_markers(items)

    segs, cur = [], None
    chapter = section = ""

    def close():
        nonlocal cur
        if cur and cur["lines"]:
            segs.append(cur)
        cur = None

    for text, page, part, pos in items:
        if cur and cur["part"] != part:
            close()
        num = None
        if is_chapter_heading(text):
            close()
            chapter, section = text[:100], ""
        elif SECTION_RE.match(text) or (pos < 3 and len(text) <= 80 and ANNEX_RE.match(text)):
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

    chunks, total_toc, over_tokens = [], 0, 0
    print(f"{'doc_id':<24}{'pages':>6}{'chunks':>8}{'avg':>7}{'max':>7}{'with para':>11}{'annex/format':>14}")
    for doc_id, pages in by_doc.items():
        pages.sort(key=lambda p: p["page"])
        meta = {k: pages[0].get(k, "") for k in META}
        segs, toc = segment_doc(pages)
        total_toc += toc
        doc_chunks = []
        for seg in merge_small(segs):
            lines = [(t, pg, r) for (t, pg), r in zip(seg["lines"], clause_refs(seg["lines"]))]
            crumb = " › ".join(x for x in [seg["chapter"], seg["section"]] if x)
            title_line = f"{meta['issuer']} {meta['doc_type']}: {meta['title']}"
            base_header = "\n".join(x for x in [title_line, crumb, f"Para {seg['para']}" if seg["para"] else ""] if x)
            pieces = split_long(lines) if joined_len(lines) > MAX_CHARS else [lines]
            pieces = [q for p in pieces for q in fit_tokens(p, base_header)]
            for i, piece in enumerate(pieces, start=1):
                ref = piece[0][2] if i > 1 else ""
                para_ref = f"{seg['para']}{ref}" if seg["para"] else ""
                header = "\n".join(x for x in [title_line, crumb, f"Para {para_ref}" if para_ref else ""] if x)
                body = "\n".join(item[0] for item in piece)
                embed_text = header + "\n\n" + body
                over_tokens += n_tokens(embed_text) > 512
                pages_in = [item[1] for item in piece]
                doc_chunks.append({
                    **meta,
                    "chunk_id": f"{doc_id}:{len(doc_chunks) + 1:05d}",
                    "para": seg["para"], "para_ref": para_ref,
                    "paras": ", ".join(dict.fromkeys(seg["paras"])),
                    "piece": i, "pieces": len(pieces),
                    "part": seg["part"], "breadcrumb": crumb,
                    "page_start": min(pages_in), "page_end": max(pages_in),
                    "text": body, "embed_text": embed_text, "n_chars": len(body),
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
    print(f"Over 512 tokens: {over_tokens}")


if __name__ == "__main__":
    main()