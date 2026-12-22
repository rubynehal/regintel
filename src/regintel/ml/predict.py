"""Classify a complaint text with the saved model.

  python -m regintel.ml.predict "I was charged twice for the same purchase and the bank won't refund it"
"""
import argparse
from functools import lru_cache

import joblib
import numpy as np

from regintel.ml.data import clean_text

MODEL_PATH = "models/complaint_classifier.joblib"


@lru_cache(maxsize=1)
def load_model(path=MODEL_PATH):
    return joblib.load(path)


def classify(text, top=3, bundle=None):
    bundle = bundle or load_model()
    model = bundle["model"]
    clf = model.named_steps["clf"]
    cleaned = [clean_text(text)]
    if hasattr(clf, "predict_proba"):
        s, kind = model.predict_proba(cleaned)[0], "probability"
    else:
        d = model.decision_function(cleaned)[0]
        s, kind = np.exp(d - d.max()) / np.exp(d - d.max()).sum(), "relative score"
    order = np.argsort(-s)[:top]
    return [{"issue": clf.classes_[i], "score": round(float(s[i]), 3), "kind": kind} for i in order]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--top", type=int, default=3)
    args = ap.parse_args()
    b = load_model()
    print(f"model: {b['name']} (test macro-F1 {b['test_metrics']['macro_f1']:.3f})\n")
    for r in classify(args.text, args.top, b):
        print(f"  {r['score']:.3f}  {r['issue']}")


if __name__ == "__main__":
    main()
