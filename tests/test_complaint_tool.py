"""classify_complaint tool tests (fake classifier; database tests skip where it doesn't exist)."""
from pathlib import Path

import pytest

from regintel.agent.bank_tools import DB_PATH
from regintel.agent.complaint_tools import PRODUCT_MAP, complaint_classification

needs_db = pytest.mark.skipif(not Path(DB_PATH).exists(), reason="synthetic database not built")


def fake_classify(text, top=3, product=None):
    fake_classify.seen = (text, product)
    return [{"issue": "Problem with a purchase shown on your statement", "score": 0.7},
            {"issue": "Fees or interest", "score": 0.2}, {"issue": "Managing an account", "score": 0.1}]


def test_invalid_complaint_id_is_rejected():
    for bad in ["50716", "CMP-1", "CMP-50716' OR 1=1 --"]:
        assert complaint_classification(bad, classify_fn=fake_classify).startswith("Invalid complaint id")


@needs_db
def test_pii_is_masked_before_classification_and_output():
    out = complaint_classification("CMP-50036", classify_fn=fake_classify)   # text has a phone number
    text_seen, product_seen = fake_classify.seen
    assert "6371597412" not in out and "6371597412" not in text_seen and "[PHONE]" in out
    assert product_seen == PRODUCT_MAP["credit_card"]
    assert out.startswith("[data:complaint:CMP-50036]") and "MODEL PREDICTION, not a fact" in out


@needs_db
def test_unknown_complaint():
    assert "No complaint with id CMP-99999" in complaint_classification("cmp-99999", classify_fn=fake_classify)
