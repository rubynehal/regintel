import json
import sys

doc, para = sys.argv[1], sys.argv[2]
for line in open("data/processed/chunks.jsonl", encoding="utf-8"):
    c = json.loads(line)
    if c["doc_id"] == doc and str(c["para"]) == para:
        print(f"--- {c['chunk_id']}  para_ref {c['para_ref']}\n{c['text']}\n")