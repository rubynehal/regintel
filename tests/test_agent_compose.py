"""Tests for writing the final answer from tool evidence (fake LLM, no network)."""
import json

from regintel.agent.compose import compose_answer, split_evidence
from regintel.rag.answer import REFUSAL

OUTPUTS = [
    "[rbi_cards:00028] RBI · rbi_cards · para 19 · pages 11-12\nClosure within seven working days; "
    "penalty Rs 500 per calendar day of delay.\n\n---\n\n[rbi_cards:00030] RBI · rbi_cards · para 20\nUnused cards.",
    "[data:rules:C-2210] Checked all 13 rules: 1 violation(s) (CARD-01).\n\n---\n\n"
    "[data:rule:CARD-01:C-2210] Rule CARD-01 VIOLATED for card K-1: requested 2026-11-02, "
    "16 working days, penalty Rs 6500.",
    "[rbi_cards:00028] duplicate block is ignored",
]


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply

    def chat(self, messages, **kw):
        self.messages = messages
        return json.dumps(self.reply)


def test_split_evidence_dedupes_and_keeps_ids():
    ids = [e["id"] for e in split_evidence(OUTPUTS)]
    assert ids == ["rbi_cards:00028", "rbi_cards:00030", "data:rules:C-2210", "data:rule:CARD-01:C-2210"]


def test_labels_are_replaced_by_real_ids():
    llm = FakeLLM({"sentences": [
        {"text": "C-2210's closure took 16 working days.", "sources": ["S4"]},
        {"text": "The rule allows seven working days, with a penalty of Rs 500 per day.", "sources": ["S1"]},
    ], "refused": False})
    r = compose_answer("Was C-2210's closure on time?", OUTPUTS, llm=llm)
    assert "[data:rule:CARD-01:C-2210]" in r["answer"] and "[rbi_cards:00028]" in r["answer"]
    assert "[S" not in r["answer"] and not r["refused"]


def test_memory_claim_with_irrelevant_source_is_flagged():
    llm = FakeLLM({"sentences": [{"text": "The GST rate is 18 percent.", "sources": ["S2"]}], "refused": False})
    r = compose_answer("GST rate?", OUTPUTS, llm=llm)
    assert r["unsupported_numbers"] == ["18"]


def test_no_evidence_means_refusal_without_calling_the_llm():
    r = compose_answer("anything", ["Invalid customer id 'x'."], llm=None)
    assert r["refused"] and r["answer"] == REFUSAL


def test_facts_of_cited_violations_are_always_appended():
    llm = FakeLLM({"sentences": [
        {"text": "The bank did not close C-2210's card on time.", "sources": ["S4"]}], "refused": False})
    r = compose_answer("Was C-2210's closure on time?", OUTPUTS, llm=llm)
    assert "Rule-check facts: CARD-01 (card K-1): requested 2026-11-02, 16 working days, penalty Rs 6500." in r["answer"]
    assert r["answer"].rstrip().endswith("[data:rule:CARD-01:C-2210]")


def test_no_facts_line_when_no_violation_is_cited():
    llm = FakeLLM({"sentences": [{"text": "Closure is due in seven working days.", "sources": ["S1"]}],
                   "refused": False})
    assert "Rule-check facts" not in compose_answer("Closure deadline?", OUTPUTS, llm=llm)["answer"]
