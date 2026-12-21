"""Validate eval/gold.jsonl against the chunk file.

Run:  python eval\\check_gold.py
      python eval\\check_gold.py --gold eval\\gold.jsonl --chunks data\\processed\\chunks.jsonl

ERRORs must be fixed. WARNs are worth a look but don't fail the check.
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = ["id", "question", "answers", "issuer", "style", "source_chunk"]
STYLES = {"natural", "keyword", "acronym", "scenario"}
ISSUERS = {"RBI", "SEBI"}
REG_WORDS = re.compile(r"\b(RBI|Reserve Bank|SEBI)\b", re.I)


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def trigram_overlap(question, passage):
    """Share of the question's word trigrams that appear word-for-word in the passage."""
    q = words(question)
    if len(q) < 3:
        return 0.0
    p = words(passage)
    p_tri = {tuple(p[i:i + 3]) for i in range(len(p) - 2)}
    q_tri = [tuple(q[i:i + 3]) for i in range(len(q) - 2)]
    return sum(t in p_tri for t in q_tri) / len(q_tri)


def load_chunks(path):
    chunks, paras_by_doc, issuer_by_doc = {}, defaultdict(set), {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            c = json.loads(line)
            chunks[c["chunk_id"]] = c
            doc = c["doc_id"]
            if c.get("para"):
                paras_by_doc[doc].add(str(c["para"]))
            extra = c.get("paras") or []
            if isinstance(extra, str):
                extra = re.split(r"[,;\s]+", extra)
            paras_by_doc[doc].update(str(p) for p in extra if p)
            if c.get("issuer"):
                issuer_by_doc[doc] = str(c["issuer"]).upper()
    return chunks, paras_by_doc, issuer_by_doc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default="eval/gold.jsonl")
    ap.add_argument("--chunks", default="data/processed/chunks.jsonl")
    args = ap.parse_args()

    if not Path(args.chunks).exists():
        sys.exit(f"Chunk file not found: {args.chunks} (pass --chunks with the right path)")

    chunks, paras_by_doc, issuer_by_doc = load_chunks(args.chunks)
    errors, warns = [], []
    rows, seen_ids, seen_q = [], set(), set()

    with open(args.gold, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                errors.append(f"line {n}: bad JSON ({e})")

    for r in rows:
        gid = r.get("id", "?")
        missing = [k for k in REQUIRED if k not in r]
        if missing:
            errors.append(f"{gid}: missing fields {missing}")
            continue

        if gid in seen_ids:
            errors.append(f"{gid}: duplicate id")
        seen_ids.add(gid)
        qnorm = " ".join(words(r["question"]))
        if qnorm in seen_q:
            errors.append(f"{gid}: duplicate question")
        seen_q.add(qnorm)

        if r["style"] not in STYLES:
            errors.append(f"{gid}: style '{r['style']}' not in {sorted(STYLES)}")
        if r["issuer"] not in ISSUERS:
            errors.append(f"{gid}: issuer '{r['issuer']}' not in {sorted(ISSUERS)}")
        if not r["answers"]:
            errors.append(f"{gid}: answers is empty")

        src = chunks.get(r["source_chunk"])
        if src is None:
            errors.append(f"{gid}: source_chunk {r['source_chunk']} not in chunk file")

        found_any = False
        for a in r["answers"]:
            doc, para = a.get("doc_id"), str(a.get("para", ""))
            if doc not in paras_by_doc:
                errors.append(f"{gid}: doc_id '{doc}' not in chunk file")
                continue
            if a is r["answers"][0] and doc in issuer_by_doc and issuer_by_doc[doc] != r["issuer"]:
                errors.append(f"{gid}: issuer {r['issuer']} but {doc} is {issuer_by_doc[doc]}")
            if para == "" or para in paras_by_doc[doc]:
                found_any = True
            else:
                warns.append(f"{gid}: para {para} not found in {doc} -> remove that answer")
        if r["answers"] and not found_any:
            errors.append(f"{gid}: none of the answer paras exist")

        if src is not None:
            src_paras = {str(src.get("para", ""))}
            if not any(a.get("doc_id") == src["doc_id"] and str(a.get("para")) in src_paras
                       for a in r["answers"]):
                warns.append(f"{gid}: source_chunk para {src.get('para')} is not among the answers")
            ov = trigram_overlap(r["question"], src.get("text", ""))
            if ov > 0.70:
                warns.append(f"{gid}: {ov:.0%} of the question is copied from the passage -> reword")

    print(f"Checked {len(rows)} questions against {len(chunks):,} chunks\n")
    print("Style:  ", dict(Counter(r.get("style") for r in rows)))
    print("Issuer: ", dict(Counter(r.get("issuer") for r in rows)))
    named = sum(bool(REG_WORDS.search(r.get("question", ""))) for r in rows)
    print(f"Routing: {named} name the regulator, {len(rows) - named} don't")
    print(f"Multi-answer questions: {sum(len(r.get('answers', [])) > 1 for r in rows)}\n")

    for w in warns:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    if errors:
        sys.exit(f"\n{len(errors)} error(s), {len(warns)} warning(s)")
    print(f"\nOK: 0 errors, {len(warns)} warning(s)")


if __name__ == "__main__":
    main()