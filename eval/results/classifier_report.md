# Complaint classifier (CFPB narratives → issue)

- Data: 135,820 narratives, 18,935 exact duplicates removed; 19 issue classes with ≥1,500 training examples, covering 80% of complaints.
- Split by date: train < 2025-10-01 (68,913), validation < 2026-01-01 (10,269), test = newest (14,211).

## Validation (model selection)

| Model | Macro-F1 | Accuracy | Top-3 accuracy | Fit (s) |
|---|---|---|---|---|
| majority class (baseline) | 0.016 | 0.179 | 0.326 | 6.2 |
| TF-IDF + logistic regression | 0.576 | 0.607 | 0.877 | 180.5 |
| TF-IDF + linear SVM | 0.561 | 0.597 | 0.858 | 29.9 |

## Test (newest complaints, evaluated once): TF-IDF + logistic regression

| Macro-F1 | Weighted-F1 | Accuracy | Top-3 accuracy |
|---|---|---|---|
| 0.550 | 0.590 | 0.602 | 0.878 |

### Per issue (test)

| Issue | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Managing an account | 0.57 | 0.75 | 0.65 | 2598 |
| Problem with a purchase shown on your statement | 0.69 | 0.79 | 0.74 | 1672 |
| Attempts to collect debt not owed | 0.58 | 0.79 | 0.67 | 1667 |
| Fraud or scam | 0.59 | 0.54 | 0.56 | 758 |
| Problem with a lender or other company charging your account | 0.39 | 0.22 | 0.28 | 714 |
| Problem when making payments | 0.51 | 0.45 | 0.48 | 670 |
| Charged fees or interest you didn't expect | 0.71 | 0.72 | 0.72 | 652 |
| Closing an account | 0.63 | 0.54 | 0.58 | 650 |
| False statements or representation | 0.51 | 0.40 | 0.45 | 635 |
| Other features, terms, or problems | 0.60 | 0.48 | 0.53 | 580 |
| Fees or interest | 0.72 | 0.74 | 0.73 | 564 |
| Written notification about debt | 0.53 | 0.35 | 0.42 | 560 |
| Getting a credit card | 0.71 | 0.59 | 0.64 | 450 |
| Other transaction problem | 0.54 | 0.41 | 0.46 | 394 |
| Opening an account | 0.67 | 0.51 | 0.58 | 352 |
| Closing your account | 0.69 | 0.54 | 0.60 | 341 |
| Incorrect information on your report | 0.51 | 0.41 | 0.45 | 338 |
| Took or threatened to take negative or legal action | 0.56 | 0.33 | 0.41 | 322 |
| Problem caused by your funds being low | 0.65 | 0.38 | 0.48 | 294 |

### Most common confusions (test)

| True issue | Predicted as | Count |
|---|---|---|
| Problem with a lender or other company charging your account | Managing an account | 346 |
| False statements or representation | Attempts to collect debt not owed | 256 |
| Closing an account | Managing an account | 250 |
| Written notification about debt | Attempts to collect debt not owed | 230 |
| Fraud or scam | Managing an account | 200 |
| Managing an account | Problem with a lender or other company charging your account | 143 |
| Took or threatened to take negative or legal action | Attempts to collect debt not owed | 134 |
| Problem with a purchase shown on your statement | Managing an account | 122 |
