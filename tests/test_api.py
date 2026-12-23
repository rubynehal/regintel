"""API tests with fake dependencies: no data, models, network or API key needed."""
import pytest
from fastapi.testclient import TestClient

from regintel.api import app as api

HIT = {"chunk_id": "rbi_cards:00028", "doc_id": "rbi_cards", "issuer": "RBI", "para": "19", "para_ref": "19",
       "page_start": 11, "page_end": 12, "part": "main", "breadcrumb": "Closure", "score": 0.03,
       "text": "Closure within seven working days."}


class FakeRetriever:
    def search(self, query, k=5, rerank=False):
        self.query = query
        return [HIT]


@pytest.fixture
def client():
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def test_health_never_exposes_the_key(client, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gsk_secret_value")
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["checks"]["llm_key_set"] is True
    assert "gsk_secret_value" not in r.text


def test_search_masks_pii_in_the_query(client):
    fake = FakeRetriever()
    api.app.dependency_overrides[api.get_retriever_dep] = lambda: fake
    r = client.post("/search", json={"query": "card closure, call me on 9876543210", "k": 3})
    assert r.status_code == 200 and r.json()["hits"][0]["chunk_id"] == "rbi_cards:00028"
    assert "9876543210" not in fake.query and r.json()["pii_masked"] == {"PHONE": 1}
    assert "X-Process-Time-ms" in r.headers


def test_ask_returns_the_answer(client):
    api.app.dependency_overrides[api.get_answer_fn] = lambda: (
        lambda q, k=6, judge=False: {"question": q, "answer": "Seven working days. [S1]", "refused": False})
    r = client.post("/ask", json={"question": "When must a card be closed?"})
    assert r.status_code == 200 and r.json()["answer"].startswith("Seven working days")


def test_rate_limit_becomes_503(client):
    def boom(q, **kw):
        raise RuntimeError("LLM call failed after 6 attempts (rate limit or connection)")
    api.app.dependency_overrides[api.get_agent_fn] = lambda: boom
    r = client.post("/agent", json={"question": "Is C-1042 compliant?"})
    assert r.status_code == 503 and "rate limit" in r.json()["detail"]


def test_rule_check_validates_the_id_and_handles_unknown_customers(client):
    api.app.dependency_overrides[api.get_rule_check_fn] = lambda: (
        lambda cid: "[data:customer:C-9999] No customer with id C-9999 exists." if cid.upper() == "C-9999"
        else f"[data:rules:{cid.upper()}] Checked all 13 rules ...")
    assert client.get("/customers/1042'; DROP TABLE x/rule-check").status_code in (404, 422)
    assert client.get("/customers/C-9999/rule-check").status_code == 404
    assert client.get("/customers/c-2210/rule-check").json()["customer_id"] == "C-2210"


def test_classify_masks_pii_before_the_model_sees_it(client):
    seen = {}

    def fake_classify(text, top=3, product=None):
        seen["text"], seen["product"] = text, product
        return [{"issue": "Fraud or scam", "score": 0.8, "kind": "probability"}]
    api.app.dependency_overrides[api.get_classify_fn] = lambda: fake_classify
    r = client.post("/classify", json={"text": "Someone used my card, mail me at a@example.com", "product": "Credit card"})
    assert r.status_code == 200 and "a@example.com" not in seen["text"] and seen["product"] == "Credit card"
    assert client.post("/classify", json={"text": "short"}).status_code == 422
