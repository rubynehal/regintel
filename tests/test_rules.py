"""The rule checks must find exactly the planted violations and ignore hard negatives."""
from pathlib import Path

import duckdb
import pytest

from regintel.data.rules import RULES

DB = Path("data/synthetic/regintel.duckdb")
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run generate_synthetic first")
SQL = {r["rule_id"]: r["sql"] for r in RULES}


@pytest.fixture(scope="module")
def con():
    c = duckdb.connect(str(DB), read_only=True)
    yield c
    c.close()


@pytest.mark.parametrize("rule_id", list(SQL))
def test_rule_matches_ground_truth(con, rule_id):
    detected = {row[0] for row in con.execute(SQL[rule_id]).fetchall()}
    planted = {row[0] for row in con.execute(
        "SELECT entity_id FROM ground_truth WHERE rule_id = ?", [rule_id]).fetchall()}
    assert detected == planted


def test_hard_negatives_not_flagged(con):
    for rule_id, entity_id in con.execute("SELECT rule_id, entity_id FROM hard_negatives").fetchall():
        flagged = {row[0] for row in con.execute(SQL[rule_id]).fetchall()}
        assert entity_id not in flagged, f"{entity_id} wrongly flagged by {rule_id}"


def test_story_customer_c2210_penalty(con):
    card = con.execute("SELECT card_id FROM cards WHERE customer_id = 'C-2210'").fetchone()[0]
    rows = {r[0]: r[2] for r in con.execute(SQL["CARD-01"]).fetchall()}
    assert card in rows and "penalty Rs 6500" in rows[card]


def test_story_customer_c1042_kyc_overdue(con):
    rows = {r[0] for r in con.execute(SQL["KYC-01"]).fetchall()}
    assert "C-1042" in rows