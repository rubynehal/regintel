"""Bank tool tests. Most need the local synthetic database; they are skipped where it doesn't exist (e.g. CI)."""
from pathlib import Path

import pytest

from regintel.agent.bank_tools import DB_PATH, customer_rule_check, customer_summary

needs_db = pytest.mark.skipif(not Path(DB_PATH).exists(), reason="synthetic database not built")


def test_invalid_customer_id_is_rejected_before_any_query():
    for bad in ["1042", "C-12", "C-1042; DROP TABLE customers", "' OR 1=1 --"]:
        assert customer_summary(bad).startswith("Invalid customer id")
        assert customer_rule_check(bad).startswith("Invalid customer id")


@needs_db
def test_story_customer_c1042_kyc_and_complaint():
    out = customer_rule_check("C-1042")
    assert "[data:rule:KYC-01:C-1042]" in out and "overdue 553 days" in out
    assert "[data:rule:CMP-01:C-1042]" in out and "75 days without response" in out


@needs_db
def test_story_customer_c2210_card_closure_penalty():
    out = customer_rule_check("c-2210")                 # lower case is accepted
    assert "[data:rule:CARD-01:C-2210]" in out
    assert "16 working days" in out and "penalty Rs 6500" in out


@needs_db
def test_unknown_customer():
    assert "No customer with id C-999999" in customer_summary("C-999999")


@needs_db
def test_summary_has_no_complaint_descriptions():
    out = customer_summary("C-1042")
    assert out.startswith("[data:customer:C-1042]")
    assert "@" not in out                               # descriptions can hold fake emails/phones
