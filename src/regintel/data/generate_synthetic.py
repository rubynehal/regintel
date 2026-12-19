"""
Generate a synthetic bank for RegIntel, with planted rule violations.

Tables written to data/synthetic/regintel.duckdb:
  customers, accounts, loans, cards, complaints   all people are fake (Faker, fixed seed)
  ground_truth     every violation planted on purpose (rule_id, entity_id)
  hard_negatives   records that look like violations but are not
  dim_date         calendar with a working-day sequence (Mon-Fri)
  params           the fixed as-of date

Run from the repo root:
  python -m regintel.data.generate_synthetic
"""
import random
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from faker import Faker

SEED = 42
AS_OF = date(2026, 12, 15)                        # fixed "today": same results every run
DB_PATH = Path("data/synthetic/regintel.duckdb")
N_CUSTOMERS = 2000
KYC_YEARS = {"high": 2, "medium": 8, "low": 10}   # RBI KYC para 42(1)
SCENARIO_IDS = {"C-1042", "C-2210"}               # hand-written stories for docs and demos

CITIES = [("Bengaluru", "Karnataka"), ("Mumbai", "Maharashtra"), ("Delhi", "Delhi"),
          ("Chennai", "Tamil Nadu"), ("Hyderabad", "Telangana"), ("Pune", "Maharashtra"),
          ("Kolkata", "West Bengal"), ("Jaipur", "Rajasthan"), ("Ahmedabad", "Gujarat"),
          ("Lucknow", "Uttar Pradesh")]
LOAN_AMOUNTS = {"digital_personal": (10_000, 500_000), "gold": (20_000, 800_000),
                "home": (1_500_000, 9_000_000), "vehicle": (300_000, 2_000_000),
                "two_wheeler": (50_000, 200_000)}
COMPLAINT_CATEGORIES = {
    "credit_card": ["billing dispute", "unauthorised transaction", "card closure delay",
                    "reward points not credited", "recovery agent conduct"],
    "savings_account": ["KYC update not processed", "account frozen", "service charges",
                        "failed transaction refund"],
    "loan": ["EMI not updated", "foreclosure charges", "interest rate change"],
    "digital_loan": ["harassment by recovery agent", "hidden charges", "loan app data misuse"],
}
TEMPLATES = [
    "I raised an issue about {cat} on my {prod} on {date} and have not received a proper response.",
    "There is a problem with my {prod}: {cat}. Please resolve this at the earliest.",
    "Complaint regarding {cat}. This has been pending since {date}.",
]
PII_TAILS = [" You can call me on {phone}.", " Please reply to {email}."]
DATE_COLS = {"date_of_birth", "relationship_start", "last_kyc_date", "last_risk_review_date",
             "ckycr_uploaded_on", "full_cdd_completed_on", "opened_on", "sanctioned_on",
             "issued_on", "activated_on", "last_used_on", "closure_requested_on", "closed_on",
             "received_on", "responded_on", "resolved_on", "date"}

rng = random.Random(SEED)
fake = Faker("en_IN")
Faker.seed(SEED)
USED = set(SCENARIO_IDS)          # ids already used by a plant (keeps plants independent)
TRUTH, NEGATIVES = [], []


# ---------- date helpers ----------

def rand_date(start: date, end: date) -> date:
    if end <= start:
        return start
    return start + timedelta(days=rng.randint(0, (end - start).days))


def no_feb29(d: date) -> date:
    return d + timedelta(days=1) if (d.month, d.day) == (2, 29) else d


def add_years(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:                            # Feb 29 in a non-leap year
        return d.replace(year=d.year + n, day=28)


def add_working_days(d: date, n: int) -> date:
    return np.busday_offset(np.datetime64(d, "D"), n, roll="forward").item()


def rand_weekday(start: date, end: date) -> date:
    d = rand_date(start, end)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


# ---------- planting helpers ----------

def pick(items, n, cond, key):
    """Choose n unused items that satisfy cond, and mark them used."""
    pool = [x for x in items if key(x) not in USED and cond(x)]
    if len(pool) < n:
        raise ValueError(f"only {len(pool)} candidates for {n} plants")
    chosen = rng.sample(pool, n)
    USED.update(key(x) for x in chosen)
    return chosen


def record(rule_id, entity_type, entity_id, customer_id):
    TRUTH.append({"rule_id": rule_id, "entity_type": entity_type,
                  "entity_id": entity_id, "customer_id": customer_id})


def negative(rule_id, entity_id, customer_id, reason):
    NEGATIVES.append({"rule_id": rule_id, "entity_id": entity_id,
                      "customer_id": customer_id, "reason": reason})


# ---------- customers ----------

def fill_compliant(c):
    """Set KYC, risk-review, CKYCR and CDD dates so the customer breaks no rule."""
    start = c["relationship_start"]
    earliest_kyc = add_years(AS_OF, -KYC_YEARS[c["risk_category"]]) + timedelta(days=30)
    c["last_kyc_date"] = no_feb29(rand_date(max(start, earliest_kyc), AS_OF - timedelta(days=1)))
    c["last_risk_review_date"] = rand_date(max(start, AS_OF - timedelta(days=170)), AS_OF)
    c["ckycr_uploaded_on"] = (start + timedelta(days=rng.randint(0, 9))
                              if start >= date(2017, 1, 1) else None)
    if c["onboarding_mode"] == "otp_ekyc" and (AS_OF - start).days > 365:
        c["full_cdd_completed_on"] = start + timedelta(days=rng.randint(30, 360))
    else:
        c["full_cdd_completed_on"] = None


def make_customers():
    customers = []
    for i in range(N_CUSTOMERS):
        mode = rng.choices(["branch", "video_kyc", "ckycr", "otp_ekyc"], [55, 15, 15, 15])[0]
        start_min = date(2023, 1, 1) if mode == "otp_ekyc" else date(2012, 1, 1)
        city, state = rng.choice(CITIES)
        c = {"customer_id": f"C-{1001 + i}", "full_name": fake.name(), "email": fake.email(),
             "phone": fake.phone_number(),
             "date_of_birth": rand_date(date(1950, 1, 1), date(2006, 12, 1)),
             "city": city, "state": state,
             "risk_category": rng.choices(["low", "medium", "high"], [70, 22, 8])[0],
             "onboarding_mode": mode,
             "relationship_start": rand_date(start_min, date(2026, 10, 1))}
        fill_compliant(c)
        customers.append(c)
    return customers


def is_pending_otp(c):
    return c["onboarding_mode"] == "otp_ekyc" and c["full_cdd_completed_on"] is None


def set_last_kyc(c, last_kyc):
    if c["relationship_start"] > last_kyc:
        c["relationship_start"] = last_kyc - timedelta(days=rng.randint(0, 1500))
    fill_compliant(c)
    c["last_kyc_date"] = last_kyc


# ---------- accounts, loans, cards, complaints ----------

def make_accounts(customers):
    accounts = []
    for i, c in enumerate(customers):
        if is_pending_otp(c):
            t, bal, cr, db = "savings", rng.randint(1_000, 90_000), rng.randint(5_000, 180_000), rng.randint(0, 40_000)
        elif c["onboarding_mode"] != "otp_ekyc" and c["customer_id"] not in SCENARIO_IDS and rng.random() < 0.04:
            t, bal, cr, db = "small", rng.randint(500, 45_000), rng.randint(1_000, 90_000), rng.randint(0, 9_500)
        else:
            t, bal, cr, db = "savings", rng.randint(1_000, 2_500_000), rng.randint(10_000, 3_000_000), rng.randint(0, 300_000)
        accounts.append({"account_id": f"A-{100001 + i}", "customer_id": c["customer_id"],
                         "account_type": t, "opened_on": c["relationship_start"],
                         "kyc_mode": c["onboarding_mode"], "current_balance": bal,
                         "fy_credits": cr, "max_month_debits": db, "status": "active"})
    return accounts


def add_loan(loans, c, product, amount, sanctioned):
    loans.append({"loan_id": f"L-{2001 + len(loans)}", "customer_id": c["customer_id"],
                  "product": product, "loan_type": "term",
                  "channel": "digital" if product == "digital_personal" else rng.choice(["branch", "digital"]),
                  "sanctioned_on": sanctioned, "amount": amount,
                  "tenure_months": rng.choice([6, 12, 24, 36, 60, 120, 240]),
                  "status": rng.choice(["active", "active", "closed"])})


def make_loans(customers):
    loans = []
    for c in customers:
        if c["customer_id"] in SCENARIO_IDS:
            continue
        if is_pending_otp(c):
            if rng.random() < 0.4:
                add_loan(loans, c, "digital_personal", rng.randint(5_000, 50_000),
                         rand_date(max(c["relationship_start"], AS_OF - timedelta(days=364)), AS_OF))
            continue
        for _ in range(rng.choices([0, 1, 2], [65, 25, 10])[0]):
            product = rng.choice(list(LOAN_AMOUNTS))
            add_loan(loans, c, product, rng.randint(*LOAN_AMOUNTS[product]),
                     rand_date(c["relationship_start"], AS_OF))
    return loans


def new_card(cards, c, issued):
    card = {"card_id": f"CC-{30001 + len(cards)}", "customer_id": c["customer_id"],
            "card_type": "credit", "issued_on": issued, "activated_on": None,
            "last_used_on": None, "closure_requested_on": None, "closed_on": None,
            "outstanding_dues": 0, "status": "issued"}
    cards.append(card)
    return card


def make_cards(customers):
    cards = []
    for c in customers:
        if c["customer_id"] in SCENARIO_IDS or rng.random() > 0.6:
            continue
        issued = rand_date(max(c["relationship_start"], date(2018, 1, 1)), AS_OF - timedelta(days=1))
        card = new_card(cards, c, issued)
        if (AS_OF - issued).days <= 30 and rng.random() < 0.5:
            continue                              # recently issued, not yet activated: allowed
        act = min(issued + timedelta(days=rng.randint(1, 25)), AS_OF)
        card.update(activated_on=act,
                    last_used_on=rand_date(max(act, AS_OF - timedelta(days=300)), AS_OF),
                    outstanding_dues=rng.choice([0, 0, rng.randint(500, 80_000)]),
                    status="active")
    return cards


def complaint_text(c, product, category, received):
    text = rng.choice(TEMPLATES).format(cat=category, prod=product.replace("_", " "),
                                        date=received.strftime("%d %b %Y"))
    has_pii = rng.random() < 0.15
    if has_pii:
        text += rng.choice(PII_TAILS).format(phone=c["phone"], email=c["email"])
    return text, has_pii


def add_complaint(complaints, c, product, category, received, responded, resolved):
    text, has_pii = complaint_text(c, product, category, received)
    complaints.append({"complaint_id": f"CMP-{50001 + len(complaints)}",
                       "customer_id": c["customer_id"], "product": product, "category": category,
                       "channel": rng.choice(["branch", "email", "phone", "mobile_app"]),
                       "received_on": received, "responded_on": responded, "resolved_on": resolved,
                       "status": "resolved" if resolved else "open",
                       "description": text, "contains_pii": has_pii})
    return complaints[-1]


def compliant_response(received):
    r = received + timedelta(days=rng.randint(1, 30))
    responded = r if r <= AS_OF else None
    resolved = None
    if responded and rng.random() < 0.85:
        x = responded + timedelta(days=rng.randint(0, 20))
        resolved = x if x <= AS_OF else None
    return responded, resolved


def make_complaints(customers, cards, loans, n=700):
    has_card = {k["customer_id"] for k in cards}
    loan_products = {}
    for l in loans:
        loan_products.setdefault(l["customer_id"], set()).add(l["product"])
    complaints = []
    pool = [c for c in customers if c["customer_id"] not in SCENARIO_IDS]
    for _ in range(n):
        c = rng.choice(pool)
        options = ["savings_account"]
        if c["customer_id"] in has_card:
            options.append("credit_card")
        prods = loan_products.get(c["customer_id"], set())
        if "digital_personal" in prods:
            options.append("digital_loan")
        if prods - {"digital_personal"}:
            options.append("loan")
        product = rng.choice(options)
        received = rand_date(max(c["relationship_start"], AS_OF - timedelta(days=400)), AS_OF)
        add_complaint(complaints, c, product, rng.choice(COMPLAINT_CATEGORIES[product]),
                      received, *compliant_response(received))
    return complaints


# ---------- write ----------

def write_table(con, name, rows):
    df = pd.DataFrame(rows)
    for col in df.columns:
        if col in DATE_COLS:
            df[col] = pd.to_datetime(df[col])
    con.register("tmp_df", df)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM tmp_df")
    con.unregister("tmp_df")
    for col in df.columns:
        if col in DATE_COLS:
            con.execute(f"ALTER TABLE {name} ALTER {col} TYPE DATE")


def make_dim_date():
    days = pd.date_range("2010-01-01", "2027-12-31", freq="D")
    dim = pd.DataFrame({"date": days.date, "is_working_day": days.weekday < 5})
    dim["working_day_seq"] = dim["is_working_day"].cumsum()   # working days up to and incl. date
    return dim


# ---------- main ----------

def main():
    cid = lambda c: c["customer_id"]
    non_otp = lambda c: c["onboarding_mode"] != "otp_ekyc"

    customers = make_customers()
    by_id = {c["customer_id"]: c for c in customers}

    # Story customers
    c1042, c2210 = by_id["C-1042"], by_id["C-2210"]
    c1042.update(risk_category="high", onboarding_mode="branch", relationship_start=date(2015, 4, 12))
    fill_compliant(c1042)
    c1042["last_kyc_date"] = date(2023, 6, 10)               # due 2025-06-10 -> overdue
    record("KYC-01", "customer", "C-1042", "C-1042")
    c2210.update(risk_category="medium", onboarding_mode="branch", relationship_start=date(2019, 8, 20))
    fill_compliant(c2210)

    # Customer-level plants
    for risk, n in [("high", 15), ("medium", 10)]:
        for c in pick(customers, n, lambda c: non_otp(c) and c["risk_category"] == risk, cid):
            set_last_kyc(c, no_feb29(add_years(AS_OF, -KYC_YEARS[risk]) - timedelta(days=rng.randint(30, 600))))
            record("KYC-01", "customer", cid(c), cid(c))
    for c in pick(customers, 15, lambda c: non_otp(c) and c["risk_category"] == "low", cid):
        set_last_kyc(c, no_feb29(add_years(AS_OF, -11) - timedelta(days=rng.randint(30, 500))))
        record("KYC-02", "customer", cid(c), cid(c))
    for c in pick(customers, 15, lambda c: non_otp(c) and c["risk_category"] == "low", cid):
        due = AS_OF - timedelta(days=rng.randint(30, 300))  # overdue, but inside the 1-year relaxation
        set_last_kyc(c, no_feb29(add_years(due, -10)))
        negative("KYC-02", cid(c), cid(c), "low risk, KYC overdue but within the one-year relaxation")
    for c in pick(customers, 20, lambda c: non_otp(c) and c["relationship_start"] <= AS_OF - timedelta(days=650), cid):
        c["last_risk_review_date"] = AS_OF - timedelta(days=rng.randint(200, 600))
        record("RISK-01", "customer", cid(c), cid(c))
    for i, c in enumerate(pick(customers, 20, lambda c: non_otp(c) and c["relationship_start"] >= date(2017, 1, 1), cid)):
        c["ckycr_uploaded_on"] = None if i % 2 else c["relationship_start"] + timedelta(days=rng.randint(15, 120))
        record("CKYC-01", "customer", cid(c), cid(c))
    for c in pick(customers, 8, lambda c: c["onboarding_mode"] == "otp_ekyc" and c["full_cdd_completed_on"] is not None, cid):
        c["full_cdd_completed_on"] = None                    # > 1 year without full CDD
        record("OTP-03", "customer", cid(c), cid(c))

    # Accounts and account-level plants
    accounts = make_accounts(customers)
    acc_cust = lambda a: a["customer_id"]
    pending = lambda a: is_pending_otp(by_id[a["customer_id"]]) and (AS_OF - by_id[a["customer_id"]]["relationship_start"]).days <= 364
    for a in pick(accounts, 6, pending, acc_cust):
        a["current_balance"] = rng.randint(110_000, 190_000)
        a["fy_credits"] = rng.randint(a["current_balance"], 199_000)
        record("OTP-01", "customer", a["customer_id"], a["customer_id"])
    for a in pick(accounts, 6, pending, acc_cust):
        a["fy_credits"] = rng.randint(210_000, 400_000)
        record("OTP-02", "customer", a["customer_id"], a["customer_id"])
    for i, a in enumerate(pick(accounts, 8, lambda a: a["account_type"] == "small", lambda a: a["account_id"])):
        if i % 3 == 0:
            a["fy_credits"] = rng.randint(110_000, 200_000)
        elif i % 3 == 1:
            a["max_month_debits"] = rng.randint(12_000, 30_000)
        else:
            a["current_balance"] = rng.randint(55_000, 90_000)
        record("SMALL-01", "account", a["account_id"], a["customer_id"])

    # Loans and OTP-04
    loans = make_loans(customers)
    for c in pick(customers, 5, lambda c: is_pending_otp(c) and (AS_OF - c["relationship_start"]).days <= 364, cid):
        loans[:] = [l for l in loans if l["customer_id"] != cid(c)]
        for _ in range(2):
            add_loan(loans, c, "digital_personal", rng.randint(35_000, 45_000),
                     rand_date(c["relationship_start"], AS_OF))
        record("OTP-04", "customer", cid(c), cid(c))
    for i, l in enumerate(loans):                             # renumber after removals
        l["loan_id"] = f"L-{2001 + i}"

    # Cards: compliant closures, plants, hard negatives
    cards = make_cards(customers)
    card_id = lambda k: k["card_id"]
    closable = lambda k: k["status"] == "active" and k["activated_on"] <= AS_OF - timedelta(days=60)
    for k in pick(cards, 70, closable, card_id):              # closed on time
        req = rand_weekday(max(k["activated_on"] + timedelta(days=30), AS_OF - timedelta(days=700)), AS_OF - timedelta(days=20))
        k.update(closure_requested_on=req, closed_on=add_working_days(req, rng.randint(1, 7)),
                 last_used_on=rand_date(k["activated_on"], req), outstanding_dues=0, status="closed")
    for i, k in enumerate(pick(cards, 12, closable, card_id)):  # CARD-01 violations
        req = rand_weekday(max(k["activated_on"] + timedelta(days=30), AS_OF - timedelta(days=150)), AS_OF - timedelta(days=20))
        closed = add_working_days(req, rng.randint(10, 25)) if i % 2 == 0 else None
        if closed and closed > AS_OF:
            closed = None
        k.update(closure_requested_on=req, closed_on=closed, last_used_on=rand_date(k["activated_on"], req),
                 outstanding_dues=0, status="closed" if closed else "closure_requested")
        record("CARD-01", "card", k["card_id"], k["customer_id"])
    for k in pick(cards, 6, closable, card_id):               # late but dues unpaid: not a violation
        req = rand_weekday(max(k["activated_on"] + timedelta(days=30), AS_OF - timedelta(days=60)), AS_OF - timedelta(days=20))
        k.update(closure_requested_on=req, closed_on=None, last_used_on=rand_date(k["activated_on"], req),
                 outstanding_dues=rng.randint(5_000, 40_000), status="closure_requested")
        negative("CARD-01", k["card_id"], k["customer_id"], "closure pending but dues unpaid")
    for k in pick(cards, 8, lambda k: by_id[k["customer_id"]]["relationship_start"] <= AS_OF - timedelta(days=260), card_id):
        k.update(issued_on=AS_OF - timedelta(days=rng.randint(60, 250)), activated_on=None,
                 last_used_on=None, outstanding_dues=0, status="issued")
        record("CARD-02", "card", k["card_id"], k["customer_id"])
    for k in pick(cards, 10, lambda k: k["status"] == "active" and by_id[k["customer_id"]]["relationship_start"] <= date(2021, 6, 1), card_id):
        last_used = AS_OF - timedelta(days=rng.randint(430, 900))
        issued = last_used - timedelta(days=rng.randint(60, 400))
        k.update(issued_on=issued, activated_on=issued + timedelta(days=5), last_used_on=last_used)
        record("CARD-03", "card", k["card_id"], k["customer_id"])

    # Story cards
    k = new_card(cards, c1042, date(2019, 2, 11))
    k.update(activated_on=date(2019, 2, 15), last_used_on=date(2026, 12, 1), outstanding_dues=23_450, status="active")
    k = new_card(cards, c2210, date(2021, 3, 5))
    k.update(activated_on=date(2021, 3, 9), last_used_on=date(2026, 10, 28),
             closure_requested_on=date(2026, 11, 2), closed_on=date(2026, 11, 24), outstanding_dues=0, status="closed")
    record("CARD-01", "card", k["card_id"], "C-2210")

    # Complaints and CMP-01
    complaints = make_complaints(customers, cards, loans)
    card_owners = {k["customer_id"] for k in cards} - SCENARIO_IDS
    for i, c in enumerate(pick(customers, 15, lambda c: cid(c) in card_owners and c["relationship_start"] <= AS_OF - timedelta(days=210), lambda c: "cmp:" + cid(c))):
        received = AS_OF - timedelta(days=rng.randint(45, 200))
        responded = received + timedelta(days=rng.randint(35, 90)) if i % 2 == 0 else None
        if responded and responded > AS_OF:
            responded = None
        row = add_complaint(complaints, c, "credit_card", rng.choice(COMPLAINT_CATEGORIES["credit_card"]),
                            received, responded, None)
        record("CMP-01", "complaint", row["complaint_id"], cid(c))
    row = add_complaint(complaints, c1042, "credit_card", "billing dispute", date(2026, 10, 1), None, None)
    record("CMP-01", "complaint", row["complaint_id"], "C-1042")
    add_complaint(complaints, c1042, "credit_card", "reward points not credited", date(2026, 12, 5), None, None)
    add_complaint(complaints, c2210, "credit_card", "card closure delay", date(2026, 11, 18), date(2026, 11, 25), date(2026, 11, 25))

    # Write everything
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))
    for name, rows in [("customers", customers), ("accounts", accounts), ("loans", loans),
                       ("cards", cards), ("complaints", complaints), ("ground_truth", TRUTH),
                       ("hard_negatives", NEGATIVES)]:
        write_table(con, name, rows)
    write_table(con, "dim_date", make_dim_date())
    con.execute(f"CREATE OR REPLACE TABLE params AS SELECT DATE '{AS_OF}' AS as_of")

    print(f"Wrote {DB_PATH}  (as of {AS_OF})\n")
    for t in ["customers", "accounts", "loans", "cards", "complaints", "ground_truth", "hard_negatives"]:
        print(f"  {t:<15} {con.execute(f'SELECT count(*) FROM {t}').fetchone()[0]:>6,}")
    print("\nPlanted violations by rule:")
    print(con.execute("SELECT rule_id, count(*) AS planted FROM ground_truth GROUP BY 1 ORDER BY 1").df().to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()