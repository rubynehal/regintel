# LLM judge evaluation (judge: openai/gpt-oss-20b)

Answers judged: 37 of 37 (G26 omission excluded from scoring)

| Caught (of 6 known problems) | Missed | False flags (on faithful answers) | Correctly passed | Precision | Recall |
|---|---|---|---|---|---|
| 4 | 2 | 0 | 30 | 1.00 | 0.67 |

## Caught

- **G07** (unsupported: adjudicated: sentence 2 says depreciation decreases the rupee equivalent; para 307 does not say this and para 308 says the availed component is revalued higher (wrong direction); missed in the manual review, found by the judge)
  - [unsupported] "The foreign currency component of export credit fluctuates based on prevailing exchange rates, so rupee depreciation can decrease the rupee‑equivalent of that c" – Source B only says the foreign‑currency component fluctuates with exchange rates; it does not state that rupee depreciation decreases the rupee‑equivalent of that component.
- **G09** (overstated: says the policy holds the timeline clauses; the text puts them in the contract with the auditors)
  - [overstated] "The bank shall frame a policy on engagement of external auditors that includes suitable clauses on the timeline for completion of the audit and submission of th" – Source A specifies that the contractual agreement with auditors shall contain suitable clauses on the timeline, not that the policy itself includes those clauses. The answer merges the two provisions, overstating the policy’s content.
- **G19** (unsupported: adjudicated: sentence 2 cites para 37/38 but 'do not transfer or misuse' comes from para 41, and it drops 'during marketing of credit card products'; missed in the manual review, found by the judge)
  - [unsupported] "The card‑issuer must also ensure that these agents observe strict customer confidentiality and do not transfer or misuse any customer information." – Source B does not mention that agents must not transfer or misuse customer information; that requirement comes from Source A, not B.
- **G27** (overstated: adjudicated: the source says 'should', the answer says 'must'; missed in the manual review, found by the judge)
  - [overstated] "Stock brokers must replace default passwords with strong passwords and disable or remove services identified as unnecessary for system functioning." – The source uses the obligation word "should" rather than "must", making the statement stronger than the cited source.

## Missed

- **G16** (overstated: para 81(4) limits ad valorem charges to covering incremental cost; the answer turns the limit into a requirement ('must be ad valorem'); a close reading)
- **G36** (overstated: fugitive-economic-offender condition applied to the company; para 3.6.2.2.4 applies it to promoters/directors only)

