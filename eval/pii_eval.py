"""Measure the PII guard (Day 9). No LLM, no network.

Three checks:
  1. complaints: does the guard flag exactly the 718 complaints' `contains_pii` labels? (precision / recall)
  2. customers: is every one of the 2,000 customers' phone numbers and e-mails found in full? (recall per format)
  3. regulations: what does the guard find in 6,607 regulation chunks? These are public office
     contacts, not customer data: the answer guard must keep them (context rule), so they are listed
     for review rather than counted as errors.
Writes eval/results/pii_eval.md.
"""
import json
import re
from collections import Counter
from pathlib import Path

import duckdb

from regintel.guard.pii import find_pii, redact

DB_PATH = "data/synthetic/regintel.duckdb"
CHUNKS = "data/processed/chunks.jsonl"


def shape(value):
    return re.sub(r"[A-Za-z]", "a", re.sub(r"\d", "9", value))


def main():
    con = duckdb.connect(DB_PATH, read_only=True)
    complaints = con.execute("SELECT complaint_id, description, contains_pii FROM complaints").fetchall()
    customers = con.execute("SELECT customer_id, phone, email FROM customers").fetchall()
    con.close()

    # 1. complaints
    tp = fp = fn = tn = 0
    misses, false_alarms = [], []
    for cid, text, label in complaints:
        flagged = bool(find_pii(text))
        if flagged and label: tp += 1
        elif flagged and not label: fp += 1; false_alarms.append((cid, text))
        elif label: fn += 1; misses.append((cid, text))
        else: tn += 1
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    leaks = sum(1 for _, t, _ in complaints if "@" in redact(t)[0] or re.search(r"\d{10}", redact(t)[0]))

    # 2. customers: the whole value must be inside a found span
    def fully_found(value, kind):
        return any(k == kind and value in text_span for k, _, _, text_span in find_pii(f"contact {value} now"))
    phone_missed = Counter(shape(p) for _, p, _ in customers if not fully_found(p, "PHONE"))
    email_missed = [e for _, _, e in customers if not fully_found(e, "EMAIL")]
    phone_shapes = Counter(shape(p) for _, p, _ in customers)

    # 3. regulations
    reg_hits, examples, n_chunks = Counter(), [], 0
    for line in open(CHUNKS, encoding="utf-8"):
        c = json.loads(line)
        n_chunks += 1
        for kind, s, e, value in find_pii(c["text"]):
            reg_hits[kind] += 1
            if len(examples) < 15:
                examples.append((c["chunk_id"], kind, value))

    out = ["# PII guard evaluation", "",
           "## 1. Synthetic complaints (718, labelled `contains_pii`)", "",
           "| Precision | Recall | True pos. | False pos. | Missed | True neg. | Left in text after masking |",
           "|---|---|---|---|---|---|---|",
           f"| {precision:.3f} | {recall:.3f} | {tp} | {fp} | {fn} | {tn} | {leaks} |", ""]
    out += [f"- missed: {cid}: {t}" for cid, t in misses[:10]]
    out += [f"- false alarm: {cid}: {t}" for cid, t in false_alarms[:10]]
    out += ["", f"## 2. Customer contact details ({len(customers):,} customers)", "",
            f"- Phones found in full: {len(customers) - sum(phone_missed.values()):,}/{len(customers):,}",
            f"- E-mails found in full: {len(customers) - len(email_missed):,}/{len(customers):,}", "",
            "| Phone format (9 = digit) | Customers | Missed |", "|---|---|---|"]
    out += [f"| `{s}` | {n} | {phone_missed.get(s, 0)} |" for s, n in phone_shapes.most_common()]
    out += [f"- missed e-mail: {e}" for e in email_missed[:10]]
    out += ["", f"## 3. Regulation chunks ({n_chunks:,}): public office contacts (kept by the answer guard)", "",
            f"Found: {dict(reg_hits) or 'nothing'}", ""]
    out += [f"- {cid} · {k} · `{v}`" for cid, k, v in examples]

    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/pii_eval.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
    print("\nWrote eval/results/pii_eval.md")


if __name__ == "__main__":
    main()
