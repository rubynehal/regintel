from regintel.ingest.chunk import boundary, is_toc, rejoin_markers, split_long, strip_footnotes


def test_strip_footnotes():
    assert strip_footnotes("Market Infrastructure Institutions216") == "Market Infrastructure Institutions"
    assert strip_footnotes("Regulations, 2018") == "Regulations, 2018"


def test_rejoin_markers():
    items = [("(a)", 1, "main"), ("The bank shall", 1, "main"),
             ("7.19.3.", 2, "main"), ("Determination of breach:", 2, "main")]
    assert [t for t, _, _ in rejoin_markers(items)] == ["(a) The bank shall",
                                                        "7.19.3. Determination of breach:"]


def test_boundary():
    assert boundary("42. Updation / Periodic Updation of KYC") == "42"
    assert boundary("4.66.4.1 Regulation 31(6) of the SEBI") == "4.66.4.1"
    assert boundary("7.19.3. Determination of breach:") == "7.19.3"
    assert boundary("2.5 per cent of the corpus") is None
    assert boundary("(a) The average shall be calculated") is None
    assert boundary("2. the aggregate of all credits") is None


def test_split_long_respects_limit():
    items = [(f"({i}) " + "x" * 300, 1) for i in range(1, 12)]
    pieces = split_long(items, 1000)
    assert len(pieces) > 1
    assert all(len("\n".join(t for t, _ in p)) <= 1000 for p in pieces)


def test_is_toc():
    toc = "\n".join(f"Chapter {i} .................... {i}" for i in range(6))
    assert is_toc(toc)
    assert not is_toc("42. Updation of KYC\nThe bank shall adopt a risk-based approach")