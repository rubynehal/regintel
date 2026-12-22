# Complaint classifier (CFPB narratives → issue): narrative + product

- Data: 135,820 narratives, 18,935 exact duplicates removed; 19 issue classes with ≥1,500 training examples, covering 80% of complaints.
- Split by date: train < 2025-10-01 (68,913), validation < 2026-01-01 (10,269), test = newest (14,211).

## Validation (model selection)

| Model | Macro-F1 | Accuracy | Top-3 accuracy | Fit (s) |
|---|---|---|---|---|
| majority class (baseline) | 0.016 | 0.179 | 0.326 | 6.6 |
| TF-IDF + logistic regression | 0.653 | 0.695 | 0.949 | 151.0 |
| TF-IDF + logistic regression (balanced) | 0.664 | 0.679 | 0.946 | 138.0 |
| TF-IDF + linear SVM | 0.644 | 0.690 | 0.932 | 29.5 |
| TF-IDF + linear SVM (balanced) | 0.658 | 0.683 | 0.926 | 31.1 |

## Test (newest complaints, evaluated once): TF-IDF + logistic regression (balanced)

| Macro-F1 | Weighted-F1 | Accuracy | Top-3 accuracy |
|---|---|---|---|
| 0.652 | 0.683 | 0.681 | 0.952 |

### Per issue (test)

| Issue | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Managing an account | 0.77 | 0.64 | 0.70 | 2598 |
| Problem with a purchase shown on your statement | 0.87 | 0.88 | 0.88 | 1672 |
| Attempts to collect debt not owed | 0.72 | 0.65 | 0.68 | 1667 |
| Fraud or scam | 0.78 | 0.93 | 0.85 | 758 |
| Problem with a lender or other company charging your account | 0.41 | 0.59 | 0.48 | 714 |
| Problem when making payments | 0.63 | 0.59 | 0.61 | 670 |
| Charged fees or interest you didn't expect | 0.78 | 0.83 | 0.80 | 652 |
| Closing an account | 0.63 | 0.71 | 0.67 | 650 |
| False statements or representation | 0.39 | 0.55 | 0.46 | 635 |
| Other features, terms, or problems | 0.61 | 0.60 | 0.60 | 580 |
| Fees or interest | 0.77 | 0.79 | 0.78 | 564 |
| Written notification about debt | 0.49 | 0.42 | 0.46 | 560 |
| Getting a credit card | 0.75 | 0.77 | 0.76 | 450 |
| Other transaction problem | 0.80 | 0.49 | 0.61 | 394 |
| Opening an account | 0.68 | 0.78 | 0.73 | 352 |
| Closing your account | 0.68 | 0.69 | 0.69 | 341 |
| Incorrect information on your report | 0.62 | 0.64 | 0.63 | 338 |
| Took or threatened to take negative or legal action | 0.47 | 0.45 | 0.46 | 322 |
| Problem caused by your funds being low | 0.59 | 0.53 | 0.56 | 294 |

### Most common confusions (test)

| True issue | Predicted as | Count |
|---|---|---|
| Managing an account | Problem with a lender or other company charging your account | 542 |
| Attempts to collect debt not owed | False statements or representation | 362 |
| Problem with a lender or other company charging your account | Managing an account | 229 |
| Managing an account | Closing an account | 222 |
| Other transaction problem | Fraud or scam | 192 |
| False statements or representation | Attempts to collect debt not owed | 157 |
| Written notification about debt | Attempts to collect debt not owed | 151 |
| Closing an account | Managing an account | 146 |
