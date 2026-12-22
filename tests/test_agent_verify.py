"""Agent checks that need no LLM, network or models."""
from regintel.agent.tools import format_hits
from regintel.agent.verify import verify_answer

TOOL_OUT = [
    "[rbi_cards:00029] RBI · rbi_cards · para 19 · pages 11-12\nClosure within seven working days.",
    "customer C-1042 ... [data:customer:C-1042]",
]


def test_valid_citations_are_grounded():
    r = verify_answer("Closure is due in seven working days [rbi_cards:00029]. "
                      "C-1042 is high risk [data:customer:C-1042].", TOOL_OUT)
    assert r["grounded"] and r["unknown_citations"] == [] and r["uncited_sentences"] == 0


def test_citation_not_returned_by_a_tool_is_flagged():
    r = verify_answer("The penalty is Rs 500 per day [rbi_cards:00099].", TOOL_OUT)
    assert r["unknown_citations"] == ["rbi_cards:00099"] and not r["grounded"]


def test_uncited_sentences_are_counted():
    r = verify_answer("Closure is due in seven working days [rbi_cards:00029]. Banks are usually quick.",
                      TOOL_OUT)
    assert r["uncited_sentences"] == 1


def test_answer_without_citations_is_not_grounded():
    assert not verify_answer("Seven days.", TOOL_OUT)["grounded"]


def test_format_hits_puts_the_id_first():
    out = format_hits([{"chunk_id": "rbi_cards:00029", "issuer": "RBI", "doc_id": "rbi_cards",
                        "para": "19", "para_ref": "19", "page_start": 11, "page_end": 12,
                        "text": "Closure within seven working days."}])
    assert out.startswith("[rbi_cards:00029] RBI · rbi_cards · para 19 · pages 11-12")
