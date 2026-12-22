# Agent evaluation

**Passed: 9/10**

| Metric | Result |
|---|---|
| Cases passed | 9/10 |
| Checks passed | 36/37 |
| Average tool calls per question | 1.2 |
| Hit the step limit | 0 |
| Answers with invalid citations | 0 |
| Answers with numbers not in their sources | 1 |
| Average seconds per question | 18.0 |

| Case | Result | Tools used | Failed checks |
|---|---|---|---|
| A01 | PASS | check_customer_rules, search_regulations | - |
| A02 | FAIL | check_customer_rules, search_regulations | mentions 16 |
| A03 | PASS | check_customer_rules, search_regulations | - |
| A04 | PASS | check_customer_rules | - |
| A05 | PASS | check_customer_rules | - |
| A06 | PASS | check_customer_rules | - |
| A07 | PASS | search_regulations | - |
| A08 | PASS | search_regulations | - |
| A09 | PASS | check_customer_rules | - |
| A10 | PASS | - | - |
