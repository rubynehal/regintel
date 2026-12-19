import duckdb

con = duckdb.connect("data/synthetic/regintel.duckdb", read_only=True)


def show(title, sql):
    print(f"\n=== {title} ===")
    print(con.execute(sql).df().to_string(index=False))


show("Violations by rule", """
    SELECT d.rule_id, r.doc_id, r.paragraph, count(*) AS n
    FROM detected_violations d JOIN rules r USING (rule_id) GROUP BY ALL ORDER BY 1""")
show("Q11: Is C-1042 due for re-KYC? (all its issues)",
     "SELECT rule_id, entity_id, detail FROM detected_violations WHERE customer_id = 'C-1042'")
show("Q12: High-risk customers with overdue KYC (first 10)", """
    SELECT d.customer_id, c.city, d.detail
    FROM detected_violations d JOIN customers c USING (customer_id)
    WHERE d.rule_id = 'KYC-01' AND c.risk_category = 'high' ORDER BY 1 LIMIT 10""")
show("Q13: C-2210 card closure",
     "SELECT rule_id, entity_id, detail FROM detected_violations WHERE customer_id = 'C-2210'")
show("Q14: Complaints for C-1042",
     "SELECT complaint_id, category, received_on, responded_on, status FROM complaints WHERE customer_id = 'C-1042'")
show("Hard negatives (should NOT be in detected_violations)",
     "SELECT rule_id, count(*) AS n, any_value(reason) AS reason FROM hard_negatives GROUP BY 1")
show("Complaints containing PII (for the Day 10 guardrails)",
     "SELECT count(*) FILTER (WHERE contains_pii) AS with_pii, count(*) AS total FROM complaints")