"""
Semantic search over the regulations index.

Run from the repo root:
  python -m regintel.rag.search "How often must high-risk customers update KYC?"
  python -m regintel.rag.search "card closure timeline" --issuer RBI -k 3
"""
import argparse

import chromadb
from sentence_transformers import SentenceTransformer

CHROMA_DIR = "data/chroma"
COLLECTION = "regintel_v1"
MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "   # bge recommendation for queries

_model = _col = None


def _load():
    """Load the model and collection once, then reuse them."""
    global _model, _col
    if _model is None:
        _model = SentenceTransformer(MODEL)
        _col = chromadb.PersistentClient(path=CHROMA_DIR).get_collection(COLLECTION)
    return _model, _col


def search(query: str, k: int = 5, where: dict | None = None) -> list[dict]:
    model, col = _load()
    q = model.encode([QUERY_PREFIX + query], normalize_embeddings=True)
    res = col.query(query_embeddings=q.tolist(), n_results=k, where=where,
                    include=["documents", "metadatas", "distances"])
    hits = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append({**meta, "text": doc, "score": round(1 - dist / 2, 4)})   # squared L2 -> cosine
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--issuer", choices=["RBI", "SEBI"])
    args = ap.parse_args()
    where = {"issuer": args.issuer} if args.issuer else None
    for i, h in enumerate(search(args.query, args.k, where), start=1):
        print(f"\n#{i}  score {h['score']}  {h['doc_id']}  para {h['para'] or '-'}  "
              f"pages {h['page_start']}-{h['page_end']}  [{h['part']}]")
        print(f"    {h['breadcrumb']}")
        print("    " + h["text"][:250].replace("\n", " ") + " ...")


if __name__ == "__main__":
    main()