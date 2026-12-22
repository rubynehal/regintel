"""Classify a complaint text with a saved model.

  python -m regintel.ml.predict "I was charged twice for the same purchase and the bank won't refund it"
  python -m regintel.ml.predict "I was charged twice ..." --product "Credit card"

With --product, the product-aware model is used (if it was trained with --with-product).
"""
import argparse
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from regintel.ml.data import clean_text, with_product

MODEL_PATH = "models/complaint_classifier.joblib"
PRODUCT_MODEL_PATH = "models/complaint_classifier_product.joblib"


@lru_cache(maxsize=2)
def load_model(path=MODEL_PATH):
    return joblib.load(path)


def pick_model(product=None):
    if product and Path(PRODUCT_MODEL_PATH).exists():
        return load_model(PRODUCT_MODEL_PATH)
    return load_model(MODEL_PATH)


def classify(text, top=3, bundle=None, product=None):
    bundle = bundle or pick_model(product)
    model = bundle["model"]
    clf = model.named_steps["clf"]
    text = clean_text(text)
    if bundle.get("use_product"):
        text = with_product(text, product)
    if hasattr(clf, "predict_proba"):
        s, kind = model.predict_proba([text])[0], "probability"
    else:
        d = model.decision_function([text])[0]
        s, kind = np.exp(d - d.max()) / np.exp(d - d.max()).sum(), "relative score"
    order = np.argsort(-s)[:top]
    return [{"issue": clf.classes_[i], "score": round(float(s[i]), 3), "kind": kind} for i in order]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--product", default=None, help='e.g. "Credit card", "Checking or savings account"')
    ap.add_argument("--top", type=int, default=3)
    args = ap.parse_args()
    b = pick_model(args.product)
    print(f"model: {b['name']}{' + product' if b.get('use_product') else ''} "
          f"(test macro-F1 {b['test_metrics']['macro_f1']:.3f})\n")
    for r in classify(args.text, args.top, b, args.product):
        print(f"  {r['score']:.3f}  {r['issue']}")


if __name__ == "__main__":
    main()
