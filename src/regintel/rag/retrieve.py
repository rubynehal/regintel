"""
Hybrid retrieval over the regulations corpus.

- BM25 (keywords) + bge-small vectors, merged with reciprocal rank fusion (RRF)
- Rule-based routing to RBI / SEBI / both from the question's words
- Soft preference for main text over annexes and formats

Use:
  from regintel.rag.retrieve import get_retriever
  hits = get_retriever().search("How often must high-risk customers update KYC?", k=5)
"""
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import chromadb
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder, SentenceTransformer
from regintel.rag.glossary import expand_query

CHUNKS = Path("data/processed/chunks.jsonl")
CHROMA_DIR = "data/chroma"
COLLECTION = "regintel_v1"
MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
CANDIDATES = 50          # how many results each method contributes before fusion
RRF_K = 60               # standard RRF constant
NON_MAIN_WEIGHT = 0.5    # annex / format chunks count half

STOPWORDS = {"the", "a", "an", "of", "to", "in", "for", "and", "or", "is", "are", "be", "been",
             "shall", "must", "what", "which", "how", "by", "on", "with", "as", "at", "from",
             "that", "this", "it", "its", "their", "should", "does", "do", "can", "may", "any",
             "if", "when", "who", "whom", "will", "there", "under", "such", "has", "have", "not"}
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")

RBI_TERMS = ["rbi", "reserve bank", "bank", "banks", "banking", "card issuer", "card-issuer",
             "credit card", "debit card", "lender", "nbfc", "ckycr", "v-cip", "fraud monitoring",
             "fmr", "outsourc", "ombudsman", "deposit account", "small account", "aadhaar otp",
             "borrower", "loan"]
SEBI_TERMS = ["sebi", "mutual fund", "amc", "asset management", "stock broker", "stockbroker",
              "broker", "depository", "depositories", "demat", "securities market", "trading account",
              "investor", "odr", "scores", "kra", "intermediar", "specialized investment fund", "nfo"]
RBI_RE = re.compile(r"\b(?:" + "|".join(map(re.escape, RBI_TERMS)) + ")", re.I)
SEBI_RE = re.compile(r"\b(?:" + "|".join(map(re.escape, SEBI_TERMS)) + ")", re.I)
RERANK_MODEL = "BAAI/bge-reranker-base"   # or "cross-encoder/ms-marco-MiniLM-L-6-v2" (smaller, faster)
RERANK_TOP = 20                           # rerank only the top 20 fused candidates


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


def route_query(query: str):
    """'RBI', 'SEBI', or None (search both)."""
    q = query.lower()
    if re.search(r"\brbi\b", q) and not re.search(r"\bsebi\b", q):
        return "RBI"
    if re.search(r"\bsebi\b", q) and not re.search(r"\brbi\b", q):
        return "SEBI"
    r, s = len(RBI_RE.findall(q)), len(SEBI_RE.findall(q))
    if r and not s:
        return "RBI"
    if s and not r:
        return "SEBI"
    return None


def rrf(ranked_lists, k: int = RRF_K) -> dict:
    scores = defaultdict(float)
    for lst in ranked_lists:
        for rank, cid in enumerate(lst, start=1):
            scores[cid] += 1.0 / (k + rank)
    return dict(scores)


class Retriever:
    def __init__(self):
        self.chunks = [json.loads(l) for l in CHUNKS.open(encoding="utf-8")]
        self.by_id = {c["chunk_id"]: c for c in self.chunks}
        self.ids = [c["chunk_id"] for c in self.chunks]
        self.issuers = np.array([c["issuer"] for c in self.chunks])
        self.bm25 = BM25Okapi([tokenize(c["embed_text"]) for c in self.chunks])
        self.model = SentenceTransformer(MODEL)
        self.col = chromadb.PersistentClient(path=CHROMA_DIR).get_collection(COLLECTION)
        got = self.col.get(ids=self.ids, include=["embeddings"])          # read stored vectors once
        emb = dict(zip(got["ids"], got["embeddings"]))
        self.vecs = np.array([emb[i] for i in self.ids], dtype=np.float32)
        self._reranker = None                # ← new
        self._texts = None 

    def vector_ranked(self, query: str, n: int, issuer=None) -> list[str]:
        """Exact cosine search over all chunk vectors (normalised, so dot product = cosine)."""
        q = self.model.encode([QUERY_PREFIX + query], normalize_embeddings=True)[0]
        sims = self.vecs @ q
        if issuer:
            sims = np.where(self.issuers == issuer, sims, -np.inf)
        top = np.argsort(-sims)[:n]
        return [self.ids[i] for i in top]

    def bm25_ranked(self, query: str, n: int, issuer=None, expand: bool = False) -> list[str]:
        scores = self.bm25.get_scores(tokenize(expand_query(query) if expand else query))
        if issuer:
            scores = np.where(self.issuers == issuer, scores, -np.inf)
        top = np.argsort(-scores)[:n]
        return [self.ids[i] for i in top if np.isfinite(scores[i]) and scores[i] > 0]

    @property
    def reranker(self):
        if self._reranker is None:
            self._reranker = CrossEncoder(RERANK_MODEL, max_length=512)
        return self._reranker

    def _rerank(self, query, hits):
        pairs = [(query, self.by_id[h["chunk_id"]]["embed_text"]) for h in hits]
        scores = self.reranker.predict(pairs)
        for h, s in zip(hits, scores):
            h["rerank_score"] = round(float(s), 4)
        return sorted(hits, key=lambda h: h["rerank_score"], reverse=True)
    
    def search(self, query: str, k: int = 5, mode: str = "hybrid",
               route: bool = True, prefer_main: bool = True,
               expand: bool = True, rerank: bool = False) -> list[dict]:
        if rerank:
            pool = self.search(query, k=RERANK_TOP, mode=mode, route=route,
                               prefer_main=prefer_main, expand=expand, rerank=False)
            return self._rerank(query, pool)[:k]
        issuer = route_query(query) if route else None
        lists = []
        if mode in ("vector", "hybrid"):
            lists.append(self.vector_ranked(query, CANDIDATES, issuer))
        if mode in ("bm25", "hybrid"):
            lists.append(self.bm25_ranked(query, CANDIDATES, issuer, expand=expand))
        scores = rrf(lists)
        if prefer_main:
            scores = {cid: s * (1.0 if self.by_id[cid]["part"] == "main" else NON_MAIN_WEIGHT)
                      for cid, s in scores.items()}
        ranked = sorted(scores, key=scores.get, reverse=True)[:k]
        return [{**{f: v for f, v in self.by_id[cid].items() if f != "embed_text"},
                 "score": round(scores[cid], 5), "routed_to": issuer or "both"} for cid in ranked]


@lru_cache(maxsize=1)
def get_retriever() -> Retriever:
    return Retriever()