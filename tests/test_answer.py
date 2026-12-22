"""Tests for grounded answering. They use a fake LLM and fake retriever, so no network or models."""
import json

from regintel.rag.answer import REFUSAL, answer, check_answer, parse_json

HITS = [
    {"chunk_id": "rbi_cards:00029", "doc_id": "rbi_cards", "issuer": "RBI", "para": "19",
     "para_ref": "19", "page_start": 11, "page_end": 12, "breadcrumb": "Closure of Credit Card",
     "text": "Any request for closure of a credit card shall be honoured within seven working days. "
             "The card-issuer shall pay a penalty of Rs 500 per calendar day of delay."},
    {"chunk_id": "rbi_cards:00030", "doc_id": "rbi_cards", "issuer": "RBI", "para": "20",
     "para_ref": "20", "page_start": 12, "page_end": 12, "breadcrumb": "Closure of Credit Card",
     "text": "If a credit card has not been used for more than one year, closure shall be initiated."},
]


class FakeRetriever:
    def search(self, query, k=6, rerank=False):
        return HITS[:k]


class FakeLLM:
    def __init__(self, reply):
        self.reply = reply
        self.messages = None

    def chat(self, messages, **kw):
        self.messages = messages
        return self.reply if isinstance(self.reply, str) else json.dumps(self.reply)


def test_valid_answer_maps_citations():
    llm = FakeLLM({"answer": "It must be closed within seven working days [S1].",
                   "citations": ["S1"], "refused": False})
    r = answer("card closure?", llm=llm, retriever=FakeRetriever())
    assert not r["refused"]
    assert [c["chunk_id"] for c in r["citations"]] == ["rbi_cards:00029"]
    assert "[S1] RBI · rbi_cards · para 19" in llm.messages[1]["content"]


def test_invented_citation_is_dropped_and_no_valid_citation_means_refusal():
    r = check_answer({"answer": "Seven days [S9].", "citations": ["S9"], "refused": False}, HITS)
    assert r["invalid_citations"] == [9]
    assert r["refused"] and r["refusal_reason"] == "no valid citations"
    assert r["answer"] == REFUSAL


def test_numbers_not_in_cited_source_are_flagged():
    r = check_answer({"answer": "Closure within 10 working days, penalty Rs 500 per day [S1].",
                      "citations": ["S1"], "refused": False}, HITS)
    assert r["unsupported_numbers"] == ["10"]


def test_model_refusal_is_kept():
    r = check_answer({"answer": REFUSAL, "citations": [], "refused": True}, HITS)
    assert r["refused"] and r["refusal_reason"] == "model refused"


def test_parse_json_handles_code_fences_and_garbage():
    assert parse_json('```json\n{"answer": "x [S1]", "refused": false}\n```')["answer"] == "x [S1]"
    assert parse_json('Here you go: {"answer": "y", "refused": true}')["refused"] is True
    assert parse_json("not json at all")["_parse_error"] is True


def test_each_sentence_needs_its_own_source():
    data = {"sentences": [
        {"text": "A closure request must be honoured within seven working days.", "sources": ["S1"]},
        {"text": "The penalty is Rs 500 per calendar day of delay.", "sources": ["S1"]},
        {"text": "Banks usually close cards the same day.", "sources": []},
    ], "refused": False}
    r = check_answer(data, HITS)
    assert not r["refused"]
    assert r["dropped_sentences"] == 1                 # the uncited sentence is removed
    assert r["answer"].count("[S1]") == 2               # every kept sentence carries its citation
    assert "same day" not in r["answer"]


def test_numbers_checked_against_that_sentences_own_sources():
    data = {"sentences": [
        {"text": "Unused cards are closed after one year.", "sources": ["S2"]},
        {"text": "The penalty is Rs 500 per day.", "sources": ["S2"]},   # 500 is in S1, not S2
    ], "refused": False}
    r = check_answer(data, HITS)
    assert r["unsupported_numbers"] == ["500"]


def test_spaced_citation_label_is_read():
    r = check_answer({"answer": "Seven working days [ S1].", "refused": False}, HITS)
    assert r["cited"] == [1] and not r["refused"]


def test_digits_inside_ids_are_not_checked_as_numbers():
    data = {"sentences": [{"text": "Under CMP-01 the bank must reply within 30 days.", "sources": ["S1"]}],
            "refused": False}
    hits = [{"text": "Complaints must be answered within 30 days.", "doc_id": "rbi_cards"}]
    r = check_answer(data, hits)
    assert r["unsupported_numbers"] == []


def test_round_bracket_labels_are_removed():
    data = {"sentences": [{"text": "It was unanswered for 75 days (S3).", "sources": ["S1"]}],
            "refused": False}
    hits = [{"text": "75 days without response", "doc_id": "data:rule:CMP-01:C-1042"}]
    r = check_answer(data, hits)
    assert "(S3)" not in r["answer"] and r["answer"].startswith("It was unanswered for 75 days.")
