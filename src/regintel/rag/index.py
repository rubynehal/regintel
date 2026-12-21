"""
Embed chunks with bge-small and store them in ChromaDB.

Run from the repo root:
  python -m regintel.rag.index
"""
import json
import time
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

CHUNKS = Path("data/processed/chunks.jsonl")
CHROMA_DIR = "data/chroma"
COLLECTION = "regintel_v1"
MODEL = "BAAI/bge-small-en-v1.5"
META_KEYS = ["doc_id", "issuer", "doc_type", "regulated_entity", "topic", "title", "issue_date",
             "updated_on", "url", "para", "para_ref", "paras", "piece", "pieces", "part", "breadcrumb",
             "page_start", "page_end", "n_chars"]


def main():
    chunks = [json.loads(l) for l in CHUNKS.open(encoding="utf-8")]
    print(f"Loaded {len(chunks):,} chunks")

    model = SentenceTransformer(MODEL)
    lengths = [len(model.tokenizer(c["embed_text"])["input_ids"]) for c in chunks]
    over = sum(n > 512 for n in lengths)
    print(f"Tokens per chunk: median {sorted(lengths)[len(lengths) // 2]}, max {max(lengths)}, "
          f"over 512 (would be cut): {over}")

    t0 = time.time()
    vectors = model.encode([c["embed_text"] for c in chunks], batch_size=32,
                           normalize_embeddings=True, show_progress_bar=True)
    secs = time.time() - t0
    print(f"Embedded in {secs:.0f}s  ({len(chunks) / secs:.0f} chunks/s)")

    client = chromadb.PersistentClient(path=CHROMA_DIR)
    try:
        client.delete_collection(COLLECTION)          # rebuild from scratch every run
    except Exception:
        pass
    col = client.create_collection(COLLECTION, metadata={"model": MODEL})
    for i in range(0, len(chunks), 500):
        batch = chunks[i:i + 500]
        col.add(ids=[c["chunk_id"] for c in batch],
                embeddings=vectors[i:i + 500].tolist(),
                documents=[c["text"] for c in batch],
                metadatas=[{k: c[k] for k in META_KEYS} for c in batch])
    print(f"Indexed {col.count():,} chunks in '{COLLECTION}' at {CHROMA_DIR}")


if __name__ == "__main__":
    main()