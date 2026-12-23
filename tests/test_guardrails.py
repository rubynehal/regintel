"""Guardrail tests: PII on the way in and out, and the LLM judge (fake LLMs, no network)."""
import json

from regintel.guard.judge import judge_sentences, split_cited_sentences
from regintel.guard.output import guard_answer, guard_input
from regintel.rag.answer import answer


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.messages = reply, None

    def chat(self, messages, **kw):
        self.messages = messages
        return json.dumps(self.reply)


class FakeRetriever:
    def search(self, query, k=6, rerank=False):
        self.query = query
        return [{"chunk_id": "rbi_fraud_risk:00061", "doc_id": "rbi_fraud_risk", "issuer": "RBI", "para": "65",
                 "para_ref": "65", "page_start": 24, "page_end": 24, "breadcrumb": "",
                 "text": "Report robberies within seven days by e-mail or call 011-24010033."}]


def test_question_pii_is_masked_before_retrieval_and_llm():
    llm = FakeLLM({"sentences": [{"text": "Within seven days.", "sources": ["S1"]}], "refused": False})
    ret = FakeRetriever()
    r = answer("My number is 9876543210. When must robberies be reported?", llm=llm, retriever=ret)
    assert "9876543210" not in ret.query and "9876543210" not in json.dumps(llm.messages)
    assert r["pii_masked"]["question"] == {"PHONE": 1}


def test_answer_keeps_numbers_quoted_from_cited_regulation_but_masks_others():
    text, masked = guard_answer("Call 011-24010033 or the customer on 9876543210.",
                                ["Report robberies ... call 011-24010033."])
    assert "011-24010033" in text and "9876543210" not in text and masked == {"PHONE": 1}


def test_guard_input_counts():
    assert guard_input("mail me at a@example.com")[1] == {"EMAIL": 1}


def test_split_cited_sentences():
    out = split_cited_sentences("Seven days. [S1] Penalty Rs 500 per day. [S1][S2]\n\n"
                                "Rule-check facts: CARD-01 (card K-1): 16 working days. [data:rule:CARD-01:C-2210]")
    assert out == [("Seven days.", ["S1"]), ("Penalty Rs 500 per day.", ["S1", "S2"]),
                   ("CARD-01 (card K-1): 16 working days.", ["data:rule:CARD-01:C-2210"])]


def test_judge_maps_verdicts_and_treats_missing_as_unsupported():
    llm = FakeLLM({"verdicts": [{"sentence": 1, "verdict": "overstated", "reason": "may became must"}]})
    v = judge_sentences("q", [("Charges must be recovered.", ["S1"]), ("Second.", ["S1"])],
                        {"S1": "Charges may be recovered."}, llm)
    assert [x["verdict"] for x in v] == ["overstated", "unsupported"]
    assert "[A] Charges may be recovered." in llm.messages[1]["content"]


def test_answer_with_judge_returns_verdicts():
    llm = FakeLLM({"sentences": [{"text": "Within seven days.", "sources": ["S1"]}], "refused": False})
    judge = FakeLLM({"verdicts": [{"sentence": 1, "verdict": "supported", "reason": ""}]})
    r = answer("When must robberies be reported?", llm=llm, retriever=FakeRetriever(), judge=True, judge_llm=judge)
    assert r["judge"][0]["verdict"] == "supported"
