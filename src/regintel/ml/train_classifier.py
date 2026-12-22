"""Train and evaluate the complaint classifier (Day 8).

Run from the repo root:
    python -m regintel.ml.train_classifier
    python -m regintel.ml.train_classifier --sample 20000     # quick trial on a random sample
    python -m regintel.ml.train_classifier --with-product     # also give the model the product

Steps: compare models on the VALIDATION period, pick the best by macro-F1, refit it on
train + validation, then evaluate ONCE on the TEST period (the newest complaints).
Writes models/complaint_classifier[_product].joblib (git-ignored),
eval/results/classifier_report[_product].md and eval/results/classifier_metrics[_product].json.
"""
import argparse
import json
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from regintel.ml.data import MIN_COUNT, load, prepare



def tfidf():
    return TfidfVectorizer(ngram_range=(1, 2), min_df=5, max_df=0.9, sublinear_tf=True,
                           max_features=300_000, strip_accents="unicode", dtype=np.float32)


def logreg(class_weight=None):
    """Logistic regression with C=4 (alpha = 1/C in scikit-learn 1.10+)."""
    try:
        return LogisticRegression(alpha=0.25, max_iter=2000, class_weight=class_weight)
    except TypeError:                       # older scikit-learn: no alpha yet
        return LogisticRegression(C=4.0, max_iter=2000, class_weight=class_weight)


def candidates():
    """"balanced" weights make mistakes on small classes cost more (counters the pull to big classes)."""
    return {
        "majority class (baseline)": Pipeline([("tfidf", TfidfVectorizer(max_features=10)),
                                               ("clf", DummyClassifier(strategy="most_frequent"))]),
        "TF-IDF + logistic regression": Pipeline([("tfidf", tfidf()), ("clf", logreg())]),
        "TF-IDF + logistic regression (balanced)": Pipeline([("tfidf", tfidf()), ("clf", logreg("balanced"))]),
        "TF-IDF + linear SVM": Pipeline([("tfidf", tfidf()), ("clf", LinearSVC(C=0.5))]),
        "TF-IDF + linear SVM (balanced)": Pipeline([("tfidf", tfidf()),
                                                    ("clf", LinearSVC(C=0.5, class_weight="balanced"))]),
    }


def scores(model, texts):
    clf = model.named_steps["clf"]
    if hasattr(clf, "predict_proba"):
        return model.predict_proba(texts)
    return model.decision_function(texts)


def top_k_accuracy(model, texts, y, k=3):
    s = scores(model, texts)
    classes = model.named_steps["clf"].classes_
    top = classes[np.argsort(-s, axis=1)[:, :k]]
    return float(np.mean([t in row for t, row in zip(y, top)]))


def evaluate(model, texts, y):
    pred = model.predict(texts)
    return {"accuracy": round(accuracy_score(y, pred), 4),
            "macro_f1": round(f1_score(y, pred, average="macro"), 4),
            "weighted_f1": round(f1_score(y, pred, average="weighted"), 4),
            "top3_accuracy": round(top_k_accuracy(model, texts, y), 4)}, pred


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", type=int, default=None, help="use a random sample of N rows (quick trial)")
    ap.add_argument("--with-product", action="store_true", help="put the product in front of each text")
    args = ap.parse_args()
    tag = "_product" if args.with_product else ""
    model_path = Path(f"models/complaint_classifier{tag}.joblib")

    raw = load()
    min_count = MIN_COUNT
    if args.sample:
        n = min(args.sample, len(raw))
        min_count = max(50, round(MIN_COUNT * n / len(raw)))     # scale the class minimum to the sample
        raw = raw.sample(n, random_state=42)
    df, info = prepare(raw, min_count=min_count, use_product=args.with_product)
    if len(info["classes"]) < 2:
        raise SystemExit(f"Only {len(info['classes'])} issue class(es) have >= {min_count} training "
                         "examples; use more data or a lower minimum.")
    tr, va, te = (df[df.split == s] for s in ("train", "val", "test"))
    print(f"{len(df):,} complaints, {len(info['classes'])} issue classes "
          f"(cover {info['coverage']:.0%} of complaints); train {len(tr):,} · val {len(va):,} · test {len(te):,}")

    results = {}
    for name, model in candidates().items():
        t0 = time.perf_counter()
        model.fit(tr.text, tr.issue)
        m, _ = evaluate(model, va.text, va.issue)
        m["fit_seconds"] = round(time.perf_counter() - t0, 1)
        results[name] = m
        print(f"  {name:32s} val macro-F1 {m['macro_f1']:.3f}  accuracy {m['accuracy']:.3f}  "
              f"top-3 {m['top3_accuracy']:.3f}  ({m['fit_seconds']} s)")

    best = max((n for n in results if "baseline" not in n), key=lambda n: results[n]["macro_f1"])
    print(f"\nBest on validation: {best}. Refitting on train + validation, then testing once ...")
    final = candidates()[best]
    trva = df[df.split != "test"]
    final.fit(trva.text, trva.issue)
    test_m, pred = evaluate(final, te.text, te.issue)
    report = classification_report(te.issue, pred, output_dict=True, zero_division=0)
    confusions = Counter((t, p) for t, p in zip(te.issue, pred) if t != p).most_common(8)

    model_path.parent.mkdir(exist_ok=True)
    joblib.dump({"model": final, "name": best, "classes": info["classes"], "info": info,
                 "use_product": args.with_product, "test_metrics": test_m}, model_path)

    title = "narrative + product" if args.with_product else "narrative only"
    out = [f"# Complaint classifier (CFPB narratives → issue): {title}", "",
           f"- Data: {info['rows_raw']:,} narratives, {info['duplicates_removed']:,} exact duplicates removed; "
           f"{len(info['classes'])} issue classes with ≥{info['min_count']:,} training examples, "
           f"covering {info['coverage']:.0%} of complaints.",
           f"- Split by date: train < {info['train_end']} ({len(tr):,}), validation < {info['val_end']} "
           f"({len(va):,}), test = newest ({len(te):,}).",
           "", "## Validation (model selection)", "",
           "| Model | Macro-F1 | Accuracy | Top-3 accuracy | Fit (s) |", "|---|---|---|---|---|"]
    for n, m in results.items():
        out.append(f"| {n} | {m['macro_f1']:.3f} | {m['accuracy']:.3f} | {m['top3_accuracy']:.3f} | {m['fit_seconds']} |")
    out += ["", f"## Test (newest complaints, evaluated once): {best}", "",
            "| Macro-F1 | Weighted-F1 | Accuracy | Top-3 accuracy |", "|---|---|---|---|",
            f"| {test_m['macro_f1']:.3f} | {test_m['weighted_f1']:.3f} | {test_m['accuracy']:.3f} | {test_m['top3_accuracy']:.3f} |",
            "", "### Per issue (test)", "", "| Issue | Precision | Recall | F1 | Support |", "|---|---|---|---|---|"]
    for c in sorted(info["classes"], key=lambda c: -report.get(c, {}).get("support", 0)):
        r = report.get(c, {})
        out.append(f"| {c} | {r.get('precision', 0):.2f} | {r.get('recall', 0):.2f} | "
                   f"{r.get('f1-score', 0):.2f} | {int(r.get('support', 0))} |")
    out += ["", "### Most common confusions (test)", "", "| True issue | Predicted as | Count |", "|---|---|---|"]
    out += [f"| {t} | {p} | {n} |" for (t, p), n in confusions]

    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path(f"eval/results/classifier_report{tag}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    Path(f"eval/results/classifier_metrics{tag}.json").write_text(json.dumps(
        {"validation": results, "selected": best, "test": test_m, "info": info}, indent=2), encoding="utf-8")
    print("\n" + "\n".join(out[out.index(f"## Test (newest complaints, evaluated once): {best}"):]))
    print(f"\nSaved {model_path}, eval/results/classifier_report{tag}.md, eval/results/classifier_metrics{tag}.json")


if __name__ == "__main__":
    main()
