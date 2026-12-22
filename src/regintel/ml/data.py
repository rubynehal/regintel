"""CFPB complaint data for the classifier (Day 8).

Task: from the narrative text, predict the complaint's `issue` (what it is about), so complaints
can be routed and those with regulatory deadlines spotted early.

Choices that keep the evaluation honest:
  * exact duplicate narratives are removed before splitting (else the same text sits in train and test);
  * the split is by date (train = older, test = newest), like a real deployment;
  * which issues count as classes is decided from the TRAINING period only.
"""
import re

import numpy as np
import pandas as pd

PARQUET = "data/processed/cfpb_complaints.parquet"
TRAIN_END = "2025-10-01"      # train: before this date
VAL_END = "2026-01-01"        # validation: TRAIN_END .. VAL_END; test: from VAL_END on
MIN_COUNT = 1500              # an issue needs this many training examples to be a class

REDACT_RE = re.compile(r"\bX{2,}(?:[/-]X{2,})*\b")      # CFPB redactions: XXXX, XX/XX/XXXX
MONEY_RE = re.compile(r"\{\$[\d,]*\.?\d*\}")             # amounts like {$1,200.00}
SPACE_RE = re.compile(r"\s+")


def clean_text(text):
    text = REDACT_RE.sub(" ", str(text))
    text = MONEY_RE.sub(" amount ", text)
    return SPACE_RE.sub(" ", text).strip()


def load(path=PARQUET):
    import duckdb
    return duckdb.sql(f"""
        SELECT complaint_id, date_received, product, issue, narrative
        FROM '{path}' WHERE narrative IS NOT NULL AND issue IS NOT NULL""").df()


def with_product(text, product):
    """Put the product in front of the text; a bank knows the product when a complaint arrives."""
    return f"[product: {product}] {text}" if product else text


def prepare(df, min_count=MIN_COUNT, train_end=TRAIN_END, val_end=VAL_END, use_product=False):
    df = df.dropna(subset=["narrative", "issue"]).copy()
    n_raw = len(df)
    df["text"] = df["narrative"].map(clean_text)
    df["date"] = pd.to_datetime(df["date_received"])
    df = df.sort_values("date").drop_duplicates("text", keep="first")
    n_dupes = n_raw - len(df)

    df["split"] = np.where(df["date"] < pd.Timestamp(train_end), "train",
                           np.where(df["date"] < pd.Timestamp(val_end), "val", "test"))
    counts = df.loc[df["split"] == "train", "issue"].value_counts()
    classes = sorted(counts[counts >= min_count].index)
    coverage = df["issue"].isin(classes).mean()
    df = df[df["issue"].isin(classes)].reset_index(drop=True)
    if use_product:                       # after de-duplication, so both versions use the same rows
        df["text"] = [with_product(t, p) for t, p in zip(df["text"], df["product"])]

    info = {"rows_raw": n_raw, "duplicates_removed": n_dupes, "classes": classes,
            "coverage": round(float(coverage), 4),
            "split_sizes": df["split"].value_counts().reindex(["train", "val", "test"]).fillna(0).astype(int).to_dict(),
            "train_end": train_end, "val_end": val_end, "min_count": min_count,
            "use_product": use_product}
    return df, info
