from regintel.guard.pii import find_pii, redact


def test_synthetic_complaint_formats_are_masked():
    for raw, kind in [("Please reply to faris08@example.org.", "EMAIL"),
                      ("You can call me on 6371597412.", "PHONE"),
                      ("You can call me on +916655914762.", "PHONE"),
                      ("You can call me on 09428434795.", "PHONE"),
                      ("Call +91 98765 43210 today", "PHONE"),
                      ("Landline 044 23456789", "PHONE"),
                      ("You can call me on 00566588339.", "PHONE"),    # Faker: 0 + ten digits starting with 0
                      ("You can call me on 1438823255.", "PHONE"),     # Faker: 10 digits, any first digit
                      ("You can call me on 0521879938.", "PHONE")]:
        masked, counts = redact(raw)
        assert counts == {kind: 1}, raw
        assert f"[{kind}]" in masked and not any(c.isdigit() for c in masked.split("[")[-1].split("]")[0])


def test_cards_aadhaar_pan():
    masked, counts = redact("Card 4111 1111 1111 1111, Aadhaar 2345 6789 0123, PAN ABCDE1234F")
    assert counts == {"CARD": 1, "AADHAAR": 1, "PAN": 1}
    assert "4111" not in masked and "ABCDE1234F" not in masked


def test_things_that_are_not_pii_are_left_alone():
    for text in ["pending since 07 Apr 2026", "balance Rs 145041, credits Rs 1364225",
                 "account A-100042, complaint CMP-50716, customer C-1042",
                 "Circular No. SEBI/HO/MIRSD/DOP/P/CIR/2021/653 dated October 28, 2021",
                 "4111 1111 1111 1112",                        # fails the Luhn check: not a card
                 "form number 0000060035",                     # zero-padded reference, not a phone
                 "for the years 2007-08-2015"]:                # year range, not a phone                   # fails the Luhn check: not a card
        assert find_pii(text) == [], text


def test_regulator_emails_are_kept():
    masked, counts = redact("e-mail doscofrmc@rbi.org.in or infotechglitch@nse.co.in, not someone@example.com")
    assert "doscofrmc@rbi.org.in" in masked and "infotechglitch@nse.co.in" in masked
    assert counts == {"EMAIL": 1}
