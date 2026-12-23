# Agent evaluation

**Passed: 12/12**

| Metric | Result |
|---|---|
| Cases passed | 12/12 |
| Checks passed | 48/48 |
| Average tool calls per question | 1.4 |
| Hit the step limit | 0 |
| Answers with invalid citations | 0 |
| Answers with numbers not in their sources | 0 |
| Average seconds per question | 16.1 |

| Case | Result | Tools used | Failed checks |
|---|---|---|---|
| A01 | PASS | check_customer_rules, search_regulations | - |
| A02 | PASS | check_customer_rules, search_regulations | - |
| A03 | PASS | get_customer, check_customer_rules, search_regulations | - |
| A04 | PASS | check_customer_rules | - |
| A05 | PASS | check_customer_rules | - |
| A06 | PASS | check_customer_rules | - |
| A07 | PASS | search_regulations | - |
| A08 | PASS | search_regulations | - |
| A09 | PASS | check_customer_rules | - |
| A10 | PASS | - | - |
| A11 | PASS | get_customer, classify_complaint, check_customer_rules | - |
| A12 | PASS | classify_complaint | - |
