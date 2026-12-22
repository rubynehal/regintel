"""Classifier tests on a tiny made-up dataset (no real data or saved model needed)."""
import pandas as pd

from regintel.ml.data import clean_text, prepare, with_product
from regintel.ml.predict import classify
from regintel.ml.train_classifier import candidates


def toy():
    rows = []
    for i in range(60):
        month = "2025-03-01" if i < 40 else ("2025-11-01" if i < 50 else "2026-02-01")
        rows.append((i, month, "Credit card", "Billing dispute", f"charged twice for purchase number {i} refund"))
        rows.append((1000 + i, month, "Debt collection", "Debt not owed", f"collector says I owe debt {i} not mine"))
    rows.append((5000, "2025-03-01", "Credit card", "Rare issue", "something rare"))
    rows.append((5001, "2025-03-02", "Credit card", "Billing dispute", "charged twice for purchase number 1 refund"))
    return pd.DataFrame(rows, columns=["complaint_id", "date_received", "product", "issue", "narrative"])


def test_clean_text_removes_redactions_and_amounts():
    assert clean_text("On XX/XX/XXXX I paid {$1,200.00} to XXXX bank") == "On I paid amount to bank"


def test_prepare_dedupes_splits_by_date_and_picks_classes_from_train():
    df, info = prepare(toy(), min_count=10)
    assert info["duplicates_removed"] == 1
    assert info["classes"] == ["Billing dispute", "Debt not owed"]      # "Rare issue" dropped
    assert info["split_sizes"] == {"train": 80, "val": 20, "test": 20}
    assert df.loc[df.split == "test", "date"].min() >= pd.Timestamp("2026-01-01")


def test_model_learns_and_classify_returns_ranked_issues():
    df, _ = prepare(toy(), min_count=10)
    model = candidates()["TF-IDF + logistic regression"]
    model.set_params(tfidf__min_df=1, tfidf__max_df=1.0)
    model.fit(df.text, df.issue)
    out = classify("I was charged twice and want a refund", top=2, bundle={"model": model})
    assert out[0]["issue"] == "Billing dispute" and out[0]["score"] >= out[1]["score"]


def test_product_prefix_is_added_after_dedupe_and_keeps_the_same_rows():
    plain, _ = prepare(toy(), min_count=10)
    prod, info = prepare(toy(), min_count=10, use_product=True)
    assert len(plain) == len(prod) and info["use_product"]
    assert prod.text.iloc[0].startswith("[product: ")
    assert with_product("text", None) == "text"


def test_balanced_variants_are_candidates():
    names = candidates()
    assert "TF-IDF + logistic regression (balanced)" in names
    assert names["TF-IDF + linear SVM (balanced)"].named_steps["clf"].class_weight == "balanced"
