"""Agent tool: classify one of the bank's complaints with the Day 8 model (Day 8/9).

The complaint text is masked for personal data BEFORE it is classified or shown to the LLM.
The prediction is labelled as a model prediction, not a fact.

Not yet in the agent's default tool list: it is added after the Day 7 evaluation, so that
evaluation measures the agent as it was built on Day 7.
"""
import re

import duckdb
from langchain_core.tools import tool

from regintel.agent.bank_tools import DB_PATH
from regintel.guard.pii import redact

COMPLAINT_ID_RE = re.compile(r"^CMP-\d{4,6}$")
# The bank's product codes -> the CFPB product names the classifier was trained with.
PRODUCT_MAP = {
    "credit_card": "Credit card",
    "savings_account": "Checking or savings account",
    "loan": "Payday loan, title loan, personal loan, or advance loan",
    "digital_loan": "Payday loan, title loan, personal loan, or advance loan",
}


def _fmt(v):
    return "-" if v is None else str(v)


def complaint_classification(complaint_id, con=None, classify_fn=None):
    cid = str(complaint_id).strip().upper()
    if not COMPLAINT_ID_RE.match(cid):
        return f"Invalid complaint id '{complaint_id}'. Complaint ids look like CMP-50716."
    own = con is None
    con = con or duckdb.connect(DB_PATH, read_only=True)
    try:
        row = con.execute("""
            SELECT complaint_id, customer_id, product, category, received_on, responded_on, resolved_on,
                   status, description
            FROM complaints WHERE complaint_id = ?""", [cid]).fetchone()
    finally:
        if own:
            con.close()
    if row is None:
        return f"[data:complaint:{cid}] No complaint with id {cid} exists in the bank's records."

    _, customer, product, category, received, responded, resolved, status, description = row
    masked, pii_counts = redact(description)
    lines = [f"[data:complaint:{cid}] Complaint {cid} of customer {customer} (synthetic data): "
             f"product {product}, bank category '{category}', received {_fmt(received)}, "
             f"responded {_fmt(responded)}, resolved {_fmt(resolved)}, status {status}.",
             f"Text (personal data masked): {masked}"]
    if pii_counts:
        lines.append(f"Masked before classification: {pii_counts}.")

    if classify_fn is None:
        try:
            from regintel.ml.predict import classify as classify_fn
        except ImportError:
            classify_fn = None
    try:
        preds = classify_fn(masked, top=3, product=PRODUCT_MAP.get(product)) if classify_fn else None
    except FileNotFoundError:
        preds = None
    if preds:
        ranked = "; ".join(f"{i}. {p['issue']} ({p['score']:.2f})" for i, p in enumerate(preds, 1))
        lines.append("MODEL PREDICTION, not a fact (classifier trained on US CFPB complaints, "
                     f"test macro-F1 0.65, top-3 accuracy 0.95): {ranked}.")
    else:
        lines.append("The complaint classifier is not available (model file not found).")
    return "\n".join(lines)


@tool
def classify_complaint(complaint_id: str) -> str:
    """Look up one of the bank's complaints by id (e.g. "CMP-50716") and predict what it is about.

    Returns the complaint's dates and status (to check response deadlines), its text with personal
    data masked, and the classifier's top-3 issue types with scores. The issue types are a MODEL
    PREDICTION, not a fact: say so when you use them. Cite as [data:complaint:<id>].
    Complaint ids for a customer are listed by get_customer.
    """
    return complaint_classification(complaint_id)


COMPLAINT_TOOLS = [classify_complaint]
