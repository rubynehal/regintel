from regintel.rag.retrieve import route_query, rrf, tokenize


def test_tokenize_keeps_hyphenated_terms_and_drops_stopwords():
    assert tokenize("What are the V-CIP standards for e-KYC?") == ["v-cip", "standards", "e-kyc"]


def test_route_query():
    assert route_query("Within how many days must a card issuer close a credit card?") == "RBI"
    assert route_query("How can an investor resolve a dispute with a stock broker?") == "SEBI"
    assert route_query("Which documents are accepted as Officially Valid Documents for KYC?") is None
    assert route_query("What does SEBI say about bank accounts of brokers?") == "SEBI"


def test_rrf_rewards_agreement():
    scores = rrf([["a", "b", "c"], ["b", "a", "d"]])
    assert max(scores, key=scores.get) in {"a", "b"}
    assert scores["a"] == scores["b"] > scores["c"] > 0
    assert scores["d"] == scores["c"]