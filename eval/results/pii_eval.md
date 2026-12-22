# PII guard evaluation

## 1. Synthetic complaints (718, labelled `contains_pii`)

| Precision | Recall | True pos. | False pos. | Missed | True neg. | Left in text after masking |
|---|---|---|---|---|---|---|
| 1.000 | 1.000 | 114 | 0 | 0 | 604 | 0 |


## 2. Customer contact details (2,000 customers)

- Phones found in full: 2,000/2,000
- E-mails found in full: 2,000/2,000

| Phone format (9 = digit) | Customers | Missed |
|---|---|---|
| `99999999999` | 670 | 0 |
| `9999999999` | 669 | 0 |
| `+999999999999` | 661 | 0 |

## 3. Regulation chunks (6,607): public office contacts (kept by the answer guard)

Found: {'PHONE': 22, 'EMAIL': 6}

- rbi_kyc:00156 · PHONE · `011-24010033`
- rbi_kyc:00156 · PHONE · `01124010034`
- rbi_kyc:00166 · PHONE · `01123092551`
- rbi_kyc:00166 · PHONE · `011-23092548`
- rbi_kyc:00167 · PHONE · `011-23092551`
- rbi_kyc:00167 · PHONE · `011-23092548`
- rbi_kyc:00171 · PHONE · `011-23092551`
- rbi_kyc:00171 · PHONE · `011-23092548`
- rbi_kyc:00202 · PHONE · `011-23314458`
- rbi_kyc:00202 · PHONE · `011-23314435`
- rbi_kyc:00202 · PHONE · `011-23314459`
- sebi_mutual_funds:00009 · PHONE · `022 - 26449233`
- sebi_mutual_funds:00034 · PHONE · `022-26449364`
- sebi_stock_brokers:00003 · PHONE · `022 26449633`
- sebi_stock_brokers:01271 · EMAIL · `xxx@email.com`
