"""Print one Day 6 answer sentence by sentence, each with the full text of the sources it cites.

Use it to settle disagreements between the judge and the manual review:
    python eval\\show_answer_sources.py G18
"""
import json
import sys

from regintel.guard.judge import split_cited_sentences

qid = sys.argv[1].upper()
row = next(r for r in map(json.loads, open("eval/results/answers.jsonl", encoding="utf-8")) if r["id"] == qid)
label_to_chunk = {s["label"]: s for s in row["sources"]}
needed = {s["chunk_id"] for s in row["sources"]}
text = {}
for line in open("data/processed/chunks.jsonl", encoding="utf-8"):
    c = json.loads(line)
    if c["chunk_id"] in needed:
        text[c["chunk_id"]] = c["text"]

print(f"{qid}: {row['question']}\n")
shown = set()
for n, (sentence, labels) in enumerate(split_cited_sentences(row["answer"]), 1):
    print(f"--- sentence {n}: {sentence}")
    print(f"    cites: {', '.join(labels)}")
    for lab in labels:
        s = label_to_chunk.get(lab)
        if s and lab not in shown:
            shown.add(lab)
            print(f"\n    [{lab}] {s['doc_id']} para {s['para_ref'] or s['para']} (pages {s['pages']}):")
            print("    " + text.get(s["chunk_id"], "(text not found)").replace("\n", "\n    "))
    print()
