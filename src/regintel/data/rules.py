"""
Rule catalogue: each rule = a requirement in the corpus + a SQL check over the synthetic bank.
Every query returns: entity_id, customer_id, detail. The as-of date comes from `params`.
"""

RULES = [
    {
        "rule_id": "KYC-01", "doc_id": "rbi_kyc", "paragraph": "42(1)", "entity_type": "customer",
        "description": "Periodic KYC updation overdue: every 2 years for high-risk and 8 years for medium-risk customers.",
        "assumption": "",
        "sql": """
            SELECT c.customer_id AS entity_id, c.customer_id,
                   format('{} risk, last KYC {}, due {}, overdue {} days',
                          c.risk_category, c.last_kyc_date, c.due, date_diff('day', c.due, p.as_of)) AS detail
            FROM (SELECT *, CAST(last_kyc_date + to_years(CASE risk_category WHEN 'high' THEN 2 ELSE 8 END) AS DATE) AS due
                  FROM customers WHERE risk_category IN ('high', 'medium')) c, params p
            WHERE p.as_of > c.due""",
    },
    {
        "rule_id": "KYC-02", "doc_id": "rbi_kyc", "paragraph": "42(1)-(2)", "entity_type": "customer",
        "description": "Low-risk individual: KYC overdue beyond 10 years plus the relaxation (one year after due, or June 30 2026, whichever is later).",
        "assumption": "",
        "sql": """
            SELECT c.customer_id AS entity_id, c.customer_id,
                   format('low risk, last KYC {}, due {}', c.last_kyc_date, c.due) AS detail
            FROM (SELECT *, CAST(last_kyc_date + INTERVAL 10 YEAR AS DATE) AS due
                  FROM customers WHERE risk_category = 'low') c, params p
            WHERE p.as_of > greatest(CAST(c.due + INTERVAL 1 YEAR AS DATE), DATE '2026-06-30')""",
    },
    {
        "rule_id": "RISK-01", "doc_id": "rbi_kyc", "paragraph": "41(1)", "entity_type": "customer",
        "description": "Risk categorisation not reviewed in the last six months.",
        "assumption": "six months = 183 days",
        "sql": """
            SELECT customer_id AS entity_id, customer_id,
                   format('last risk review {} ({} days ago)', last_risk_review_date,
                          date_diff('day', last_risk_review_date, p.as_of)) AS detail
            FROM customers, params p
            WHERE date_diff('day', last_risk_review_date, p.as_of) > 183""",
    },
    {
        "rule_id": "CKYC-01", "doc_id": "rbi_kyc", "paragraph": "65(2), 65(5)", "entity_type": "customer",
        "description": "KYC records not uploaded to CKYCR within 10 days of account opening.",
        "assumption": "applies to accounts opened on or after 2017-01-01",
        "sql": """
            SELECT customer_id AS entity_id, customer_id,
                   format('opened {}, uploaded {}', relationship_start, coalesce(CAST(ckycr_uploaded_on AS VARCHAR), 'never')) AS detail
            FROM customers
            WHERE relationship_start >= DATE '2017-01-01'
              AND (ckycr_uploaded_on IS NULL OR date_diff('day', relationship_start, ckycr_uploaded_on) > 10)""",
    },
    {
        "rule_id": "OTP-01", "doc_id": "rbi_kyc", "paragraph": "25(3)", "entity_type": "customer",
        "description": "OTP e-KYC account with full CDD pending: aggregate deposit balance above Rs 1 lakh.",
        "assumption": "",
        "sql": """
            SELECT c.customer_id AS entity_id, c.customer_id,
                   format('aggregate balance Rs {}', sum(a.current_balance)) AS detail
            FROM customers c JOIN accounts a USING (customer_id)
            WHERE c.onboarding_mode = 'otp_ekyc' AND c.full_cdd_completed_on IS NULL
            GROUP BY c.customer_id HAVING sum(a.current_balance) > 100000""",
    },
    {
        "rule_id": "OTP-02", "doc_id": "rbi_kyc", "paragraph": "25(4)", "entity_type": "customer",
        "description": "OTP e-KYC account: credits in the financial year above Rs 2 lakh.",
        "assumption": "",
        "sql": """
            SELECT c.customer_id AS entity_id, c.customer_id,
                   format('credits this FY Rs {}', sum(a.fy_credits)) AS detail
            FROM customers c JOIN accounts a USING (customer_id)
            WHERE c.onboarding_mode = 'otp_ekyc' AND c.full_cdd_completed_on IS NULL
            GROUP BY c.customer_id HAVING sum(a.fy_credits) > 200000""",
    },
    {
        "rule_id": "OTP-03", "doc_id": "rbi_kyc", "paragraph": "25(6)", "entity_type": "customer",
        "description": "OTP e-KYC account operating for more than one year without full CDD.",
        "assumption": "",
        "sql": """
            SELECT customer_id AS entity_id, customer_id,
                   format('opened {}, {} days without full CDD', relationship_start,
                          date_diff('day', relationship_start, p.as_of)) AS detail
            FROM customers, params p
            WHERE onboarding_mode = 'otp_ekyc' AND full_cdd_completed_on IS NULL
              AND date_diff('day', relationship_start, p.as_of) > 365""",
    },
    {
        "rule_id": "OTP-04", "doc_id": "rbi_kyc", "paragraph": "25(5)", "entity_type": "customer",
        "description": "OTP e-KYC customer: term loans sanctioned in a year above Rs 60,000.",
        "assumption": "a year = the last 365 days",
        "sql": """
            SELECT c.customer_id AS entity_id, c.customer_id,
                   format('loans in last 365 days Rs {}', sum(l.amount)) AS detail
            FROM customers c JOIN loans l USING (customer_id) CROSS JOIN params p
            WHERE c.onboarding_mode = 'otp_ekyc' AND c.full_cdd_completed_on IS NULL
              AND date_diff('day', l.sanctioned_on, p.as_of) < 365
            GROUP BY c.customer_id HAVING sum(l.amount) > 60000""",
    },
    {
        "rule_id": "SMALL-01", "doc_id": "rbi_kyc", "paragraph": "28", "entity_type": "account",
        "description": "Small account limit breached (credits Rs 1 lakh/FY, withdrawals Rs 10,000/month, balance Rs 50,000).",
        "assumption": "credits from government grants are not modelled",
        "sql": """
            SELECT account_id AS entity_id, customer_id,
                   format('credits Rs {}, max monthly debits Rs {}, balance Rs {}', fy_credits, max_month_debits, current_balance) AS detail
            FROM accounts
            WHERE account_type = 'small'
              AND (fy_credits > 100000 OR max_month_debits > 10000 OR current_balance > 50000)""",
    },
    {
        "rule_id": "CARD-01", "doc_id": "rbi_cards", "paragraph": "19", "entity_type": "card",
        "description": "Card closure not completed within 7 working days of request (dues paid); penalty Rs 500 per calendar day of delay.",
        "assumption": "working days = Mon-Fri; bank holidays not modelled",
        "sql": """
            SELECT k.card_id AS entity_id, k.customer_id,
                   format('requested {}, {} working days, penalty Rs {}', k.closure_requested_on,
                          e.working_day_seq - r.working_day_seq,
                          500 * date_diff('day', dl.date, coalesce(k.closed_on, p.as_of))) AS detail
            FROM cards k CROSS JOIN params p
            JOIN dim_date r  ON r.date = k.closure_requested_on
            JOIN dim_date e  ON e.date = coalesce(k.closed_on, p.as_of)
            JOIN dim_date dl ON dl.is_working_day AND dl.working_day_seq = r.working_day_seq + 7
            WHERE k.closure_requested_on IS NOT NULL AND k.outstanding_dues = 0
              AND e.working_day_seq - r.working_day_seq > 7""",
    },
    {
        "rule_id": "CARD-02", "doc_id": "rbi_cards", "paragraph": "11(6)", "entity_type": "card",
        "description": "Card not activated within 30 days and not closed within 7 working days of seeking consent.",
        "assumption": "consent assumed sought on day 30 after issue",
        "sql": """
            SELECT k.card_id AS entity_id, k.customer_id,
                   format('issued {}, never activated', k.issued_on) AS detail
            FROM cards k CROSS JOIN params p
            JOIN dim_date s ON s.date = CAST(k.issued_on + INTERVAL 30 DAY AS DATE)
            JOIN dim_date e ON e.date = p.as_of
            WHERE k.activated_on IS NULL AND k.status = 'issued'
              AND e.working_day_seq - s.working_day_seq > 7""",
    },
    {
        "rule_id": "CARD-03", "doc_id": "rbi_cards", "paragraph": "20", "entity_type": "card",
        "description": "Card unused for over one year not closed within 30 days of intimation.",
        "assumption": "intimation assumed on day 365 of no use",
        "sql": """
            SELECT card_id AS entity_id, customer_id,
                   format('last used {} ({} days ago)', last_used_on, date_diff('day', last_used_on, p.as_of)) AS detail
            FROM cards CROSS JOIN params p
            WHERE status = 'active' AND date_diff('day', last_used_on, p.as_of) > 395""",
    },
    {
        "rule_id": "CMP-01", "doc_id": "rbi_cards", "paragraph": "85 (and 25)", "entity_type": "complaint",
        "description": "Card complaint without a response within 30 days; customer may escalate to the RBI Ombudsman.",
        "assumption": "",
        "sql": """
            SELECT complaint_id AS entity_id, customer_id,
                   format('{}: received {}, {} days without response', category, received_on,
                          date_diff('day', received_on, coalesce(responded_on, p.as_of))) AS detail
            FROM complaints CROSS JOIN params p
            WHERE product = 'credit_card'
              AND date_diff('day', received_on, coalesce(responded_on, p.as_of)) > 30""",
    },
]