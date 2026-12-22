# Complaint classifier (CFPB narratives → issue): narrative only

- Data: 135,820 narratives, 18,935 exact duplicates removed; 19 issue classes with ≥1,500 training examples, covering 80% of complaints.
- Split by date: train < 2025-10-01 (68,913), validation < 2026-01-01 (10,269), test = newest (14,211).

## Validation (model selection)

| Model | Macro-F1 | Accuracy | Top-3 accuracy | Fit (s) |
|---|---|---|---|---|
| majority class (baseline) | 0.016 | 0.179 | 0.326 | 7.6 |
| TF-IDF + logistic regression | 0.576 | 0.607 | 0.877 | 193.5 |
| TF-IDF + logistic regression (balanced) | 0.590 | 0.598 | 0.872 | 163.0 |
| TF-IDF + linear SVM | 0.561 | 0.597 | 0.858 | 34.2 |
| TF-IDF + linear SVM (balanced) | 0.574 | 0.590 | 0.848 | 36.9 |

## Test (newest complaints, evaluated once): TF-IDF + logistic regression (balanced)

| Macro-F1 | Weighted-F1 | Accuracy | Top-3 accuracy |
|---|---|---|---|
| 0.564 | 0.589 | 0.588 | 0.873 |

### Per issue (test)

| Issue | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Managing an account | 0.68 | 0.54 | 0.60 | 2598 |
| Problem with a purchase shown on your statement | 0.73 | 0.78 | 0.75 | 1672 |
| Attempts to collect debt not owed | 0.67 | 0.56 | 0.61 | 1667 |
| Fraud or scam | 0.53 | 0.68 | 0.59 | 758 |
| Problem with a lender or other company charging your account | 0.32 | 0.43 | 0.37 | 714 |
| Problem when making payments | 0.51 | 0.52 | 0.51 | 670 |
| Charged fees or interest you didn't expect | 0.71 | 0.72 | 0.72 | 652 |
| Closing an account | 0.57 | 0.70 | 0.63 | 650 |
| False statements or representation | 0.38 | 0.52 | 0.44 | 635 |
| Other features, terms, or problems | 0.55 | 0.53 | 0.54 | 580 |
| Fees or interest | 0.69 | 0.75 | 0.72 | 564 |
| Written notification about debt | 0.45 | 0.41 | 0.43 | 560 |
| Getting a credit card | 0.64 | 0.66 | 0.65 | 450 |
| Other transaction problem | 0.69 | 0.36 | 0.47 | 394 |
| Opening an account | 0.61 | 0.70 | 0.65 | 352 |
| Closing your account | 0.64 | 0.62 | 0.63 | 341 |
| Incorrect information on your report | 0.46 | 0.50 | 0.48 | 338 |
| Took or threatened to take negative or legal action | 0.43 | 0.41 | 0.42 | 322 |
| Problem caused by your funds being low | 0.56 | 0.48 | 0.51 | 294 |

### Most common confusions (test)

| True issue | Predicted as | Count |
|---|---|---|
| Managing an account | Problem with a lender or other company charging your account | 408 |
| Attempts to collect debt not owed | False statements or representation | 335 |
| Managing an account | Closing an account | 215 |
| Managing an account | Fraud or scam | 208 |
| Problem with a lender or other company charging your account | Managing an account | 160 |
| Attempts to collect debt not owed | Written notification about debt | 148 |
| False statements or representation | Attempts to collect debt not owed | 123 |
| Closing an account | Managing an account | 122 |
