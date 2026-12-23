"""RegIntel HTTP API (Day 10).

Run locally:   uvicorn regintel.api.app:app --reload        then open http://127.0.0.1:8000/docs
In Docker:     docker compose up --build

Endpoints
  GET  /health                               what is loaded (data, model, LLM key present?) - no secrets
  POST /search                               hybrid retrieval only (no LLM)
  POST /ask                                  cited answer from the regulations (LLM)
  POST /agent                                agent with tools over regulations + synthetic bank (LLM)
  GET  /customers/{customer_id}/rule-check   the 13 rule checks for one customer (no LLM)
  POST /classify                             complaint issue classifier (no LLM; personal data masked first)

Every question or text is passed through the PII guard before it is used. LLM rate limits become
HTTP 503 with a clear message instead of a crash.
"""
import os
import time
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Path as PathParam, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv()                     # read .env when running locally (Docker passes it via env_file)

from regintel.guard.pii import redact

VERSION = "0.10.0"
class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"        # so every client (incl. PowerShell 5.1) reads UTF-8


app = FastAPI(title="RegIntel API", version=VERSION, default_response_class=UTF8JSONResponse,
              description="Compliance copilot over RBI & SEBI documents and a synthetic bank.")

# ---------- dependencies (overridden in tests, so tests need no data, models or API key) ----------
def get_retriever_dep():
    from regintel.rag.retrieve import get_retriever
    return get_retriever()


def get_answer_fn():
    from regintel.rag.answer import answer
    return answer


def get_agent_fn():
    from regintel.agent.graph import run
    return run


def get_rule_check_fn():
    from regintel.agent.bank_tools import customer_rule_check
    return customer_rule_check


def get_classify_fn():
    from regintel.ml.predict import classify
    return classify


# ---------- request models ----------
class SearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    k: int = Field(5, ge=1, le=20)
    rerank: bool = False


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    k: int = Field(6, ge=1, le=10)
    judge: bool = False


class AgentRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    judge: bool = False


class ClassifyRequest(BaseModel):
    text: str = Field(min_length=10, max_length=5000)
    product: Optional[str] = Field(None, description='CFPB product name, e.g. "Credit card"')
    top: int = Field(3, ge=1, le=5)


# ---------- helpers ----------
def llm_errors_as_http(exc):
    msg = str(exc)
    if "rate limit" in msg.lower() or "429" in msg:
        raise HTTPException(503, "The LLM's free-tier rate limit was reached. Try again later.") from exc
    raise HTTPException(500, f"LLM call failed: {type(exc).__name__}") from exc


@app.middleware("http")
async def timing_header(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time-ms"] = str(round((time.perf_counter() - t0) * 1000))
    return response


# ---------- endpoints ----------
@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/health")
def health():
    checks = {
        "chunks": Path("data/processed/chunks.jsonl").exists(),
        "vector_index": Path("data/chroma").exists(),
        "synthetic_bank": Path("data/synthetic/regintel.duckdb").exists(),
        "classifier": Path("models/complaint_classifier.joblib").exists(),
        "llm_key_set": bool(os.getenv("LLM_API_KEY")),            # only whether it is set, never the value
    }
    return {"status": "ok" if all(checks.values()) else "degraded", "version": VERSION, "checks": checks}


@app.post("/search")
def search(req: SearchRequest, retriever=Depends(get_retriever_dep)):
    query, pii = redact(req.query)
    hits = retriever.search(query, k=req.k, rerank=req.rerank)
    return {"query": query, "pii_masked": pii, "hits": [
        {"chunk_id": h.get("chunk_id"), "doc_id": h.get("doc_id"), "issuer": h.get("issuer"),
         "para": h.get("para_ref") or h.get("para"), "pages": f"{h.get('page_start')}-{h.get('page_end')}",
         "part": h.get("part"), "breadcrumb": h.get("breadcrumb"), "score": h.get("score"),
         "text": (h.get("text") or "")[:800]} for h in hits]}


@app.post("/ask")
def ask(req: AskRequest, answer_fn=Depends(get_answer_fn)):
    try:
        r = answer_fn(req.question, k=req.k, judge=req.judge)     # the PII guard runs inside answer()
    except Exception as e:                                        # noqa: BLE001
        llm_errors_as_http(e)
    return {k: r.get(k) for k in ("question", "answer", "refused", "refusal_reason", "citations",
                                  "unsupported_numbers", "pii_masked", "judge", "retrieval_ms", "llm_ms")}


@app.post("/agent")
def agent(req: AgentRequest, run_fn=Depends(get_agent_fn)):
    try:
        r = run_fn(req.question, judge=req.judge)                 # the PII guard runs inside run()
    except Exception as e:                                        # noqa: BLE001
        llm_errors_as_http(e)
    return {k: r.get(k) for k in ("question", "answer", "refused", "refusal_reason", "tool_calls", "cited",
                                  "unknown_citations", "unsupported_numbers", "pii_masked", "judge",
                                  "stopped_at_limit")}


@app.get("/customers/{customer_id}/rule-check")
def rule_check(customer_id: str = PathParam(pattern=r"^[Cc]-\d{3,6}$"), check_fn=Depends(get_rule_check_fn)):
    report = check_fn(customer_id)
    if "No customer with id" in report:
        raise HTTPException(404, f"No customer {customer_id.upper()} in the synthetic bank.")
    return {"customer_id": customer_id.upper(), "report": report}


@app.post("/classify")
def classify(req: ClassifyRequest, classify_fn=Depends(get_classify_fn)):
    text, pii = redact(req.text)
    try:
        preds = classify_fn(text, top=req.top, product=req.product)
    except FileNotFoundError as e:
        raise HTTPException(503, "Classifier model not found; train it with "
                                 "python -m regintel.ml.train_classifier --with-product") from e
    return {"predictions": preds, "pii_masked": pii,
            "note": "Model prediction, not a fact (trained on US CFPB complaints)."}
