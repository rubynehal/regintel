# Rule sources (verified against the official PDFs)

Checked on 2026-12-19 against `data/raw/rbi/rbi_kyc.pdf` (updated as on Nov 27, 2026) and
`data/raw/rbi/rbi_cards.pdf` (updated as on Oct 1, 2026). Page = printed page number,
which equals the PDF page number in both files.

| Rule | Document | Para | Page | What the text says (short) | Verified |
|---|---|---|---|---|---|
| KYC-01 | rbi_kyc | 42(1) | 42 | Periodic updation at least once every 2 years (high risk), 8 years (medium), 10 years (low), from account opening / last KYC updation | ✅ |
| KYC-02 | rbi_kyc | 42(2) | 42 | Low-risk individual: allow transactions; KYC updation within one year of falling due or up to June 30, 2026, whichever is later | ✅ |
| RISK-01 | rbi_kyc | 41(1) | 41 | Periodic review of risk categorisation at least once in every six months | ✅ |
| CKYC-01 | rbi_kyc | 65(2), 65(5) | 60-61 | Upload KYC records to CKYCR within 10 days of the account-based relationship; all new individual accounts opened on or after Jan 1, 2017 | ✅ |
| OTP-01 | rbi_kyc | 25(3) | 30-31 | OTP e-KYC (non-face-to-face): aggregate balance of all deposit accounts not above Rs 1 lakh, else operations cease until CDD | ✅ |
| OTP-02 | rbi_kyc | 25(4) | 31 | Aggregate credits in a financial year not above Rs 2 lakh | ✅ |
| OTP-04 | rbi_kyc | 25(5) | 31 | Only term loans; aggregate sanctioned not above Rs 60,000 in a year | ✅ |
| OTP-03 | rbi_kyc | 25(6)-(7) | 31 | Cannot operate more than one year without full identification; then deposit accounts closed, borrowal accounts no further debits | ✅ |
| SMALL-01 | rbi_kyc | 28 | 36 | Small account: credits Rs 1 lakh per FY, withdrawals and transfers Rs 10,000 per month, balance Rs 50,000 at any time | ✅ |
| CARD-01 | rbi_cards | 19 | 11 | Closure within seven working days, subject to dues paid; Rs 500 per calendar day of delay | ✅ |
| CARD-02 | rbi_cards | 11(6) | 8 | Not activated for more than 30 days: seek OTP consent; if none, close within seven working days of seeking confirmation | ✅ |
| CARD-03 | rbi_cards | 20 | 12 | Not used for more than one year: initiate closure after intimation; close if no reply within 30 days, subject to dues | ✅ |
| CMP-01 | rbi_cards | 85 (and 25) | 27 (15) | No response within 30 days: customer may complain to the RBI Ombudsman; disputed bills explained within 30 days | ✅ |

## Assumptions (not settled by the text, chosen by me)
- Working days = Monday-Friday; bank holidays not modelled.
- "Six months" = 183 days. "In a year" for OTP loans = last 365 days.
- CARD-02: consent assumed sought on day 30 after issue.
- CARD-03: intimation assumed on day 365 of no use.
- SMALL-01: credits from government grants (exempt from the balance limit) not modelled.
- CARD-01: the Rs 500/day penalty counts calendar days after the 7th working day, until closure (or the as-of date if still open).
