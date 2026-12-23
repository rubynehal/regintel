# LLM judge evaluation (judge: openai/gpt-oss-20b)

Answers judged: 37 of 37 (G26 omission excluded from scoring)

| Caught (of 4 known meaning changes) | Missed | False flags (on faithful answers) | Correctly passed | Precision | Recall |
|---|---|---|---|---|---|
| 1 | 3 | 3 | 29 | 0.25 | 0.25 |

## Caught

- **G09** (overstated: says the policy holds the timeline clauses; the text puts them in the contract with the auditors)
  - [overstated] "The bank shall frame a policy on engagement of external auditors that includes suitable clauses on the timeline for completion of the audit and submission of th" – Source A specifies that the contractual agreement with auditors shall contain suitable clauses on the timeline, not that the policy itself includes those clauses. The answer merges the two provisions, overstating the policy’s content.

## Missed

- **G16** (overstated: ad valorem charges allowed only to cover incremental cost became 'must be ad valorem')
- **G18** (overstated: charges 'may be recovered' became 'is to be borne' by the locker-hirer)
- **G36** (overstated: fugitive-economic-offender condition applied to the company; the text applies it to promoters/directors)

## False flags: read these, the review may have missed something

- **G07** (faithful)
  - [unsupported] "The foreign currency component of export credit fluctuates based on prevailing exchange rates, so rupee depreciation can decrease the rupee‑equivalent of that c" – Source B only says the foreign‑currency component fluctuates with exchange rates; it does not state that rupee depreciation decreases the rupee‑equivalent of that component.
- **G19** (faithful)
  - [unsupported] "The card‑issuer must also ensure that these agents observe strict customer confidentiality and do not transfer or misuse any customer information." – Source B does not mention that agents must not transfer or misuse customer information; that requirement comes from Source A, not B.
- **G27** (faithful)
  - [overstated] "Stock brokers must replace default passwords with strong passwords and disable or remove services identified as unnecessary for system functioning." – The source uses the obligation word "should" rather than "must", making the statement stronger than the cited source.

