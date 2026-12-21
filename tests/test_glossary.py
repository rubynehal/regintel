from regintel.rag.glossary import expand_query


def test_expand_query_both_directions():
    # acronym -> full form
    assert "fraud monitoring return" in expand_query("When is the FMR due?").lower()
    # full form -> acronym
    assert "fmr" in expand_query("fraud monitoring return deadline").lower().split()
    # plural acronym still matches
    assert "suspicious transaction report" in expand_query("How are STRs filed?").lower()
    # acronym inside another word does not match
    assert expand_query("stream processing") == "stream processing"
    # nothing to expand
    assert expand_query("hello world") == "hello world"