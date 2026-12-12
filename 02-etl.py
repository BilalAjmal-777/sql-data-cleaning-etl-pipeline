#!/usr/bin/env python3
"""DesiKart order cleaning pipeline.

Reads raw-data/customer-orders-raw.csv into a staging table, cleans it
rule by rule, and loads the result into the customers and orders tables.
Every rule writes one row to cleaning_log with the number of rows it
touched, so the whole run can be audited later.

Stdlib only: csv, sqlite3, re, datetime. No pandas.
Run:  python3 02-etl.py
"""

import csv
import os
import re
import sqlite3
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
RAW_CSV = os.path.join(BASE, "raw-data", "customer-orders-raw.csv")
SCHEMA_SQL = os.path.join(BASE, "01-schema.sql")
DB_PATH = os.path.join(BASE, "etl-orders.db")

FIELDS = ["order_id", "order_date", "customer_name", "email", "phone",
          "city", "product", "quantity", "unit_price", "payment_method"]

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

CITY_MAP = {
    "islamabad": "Islamabad", "isb": "Islamabad",
    "rawalpindi": "Rawalpindi", "rwp": "Rawalpindi", "pindi": "Rawalpindi",
    "lahore": "Lahore", "lhr": "Lahore",
    "karachi": "Karachi", "khi": "Karachi",
}

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y"]


def parse_date(raw):
    """Try every known format. Returns YYYY-MM-DD, or None if unparseable."""
    raw = (raw or "").strip()
    if not raw:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def clean_price(raw):
    """Strip Rs., commas and spaces, then cast to float. None if it fails."""
    s = (raw or "").strip()
    s = s.replace("Rs.", "").replace("Rs", "").replace(",", "").strip()
    if not s:
        return None
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def clean_quantity(raw):
    """Cast to int. Returns None when the value is not a number."""
    s = (raw or "").strip()
    try:
        return int(float(s))
    except ValueError:
        return None


def title_case(text):
    fixes = {"Led": "LED"}
    words = []
    for word in text.split():
        fixed = word.capitalize()
        words.append(fixes.get(fixed, fixed))
    return " ".join(words)


# Canonical spelling for each payment method, keyed by lowercase.
PAYMENT_MAP = {
    "cash on delivery": "Cash on Delivery",
    "cod": "Cash on Delivery",
    "jazzcash": "JazzCash",
    "easypaisa": "Easypaisa",
    "bank transfer": "Bank Transfer",
    "credit card": "Credit Card",
}


def log_rule(cur, rule_name, rows_affected, example=""):
    cur.execute(
        "INSERT INTO cleaning_log (rule_name, rows_affected, example, run_at)"
        " VALUES (?, ?, ?, datetime('now'))",
        (rule_name, rows_affected, example),
    )


def main():
    # Fresh database on every run, so results are reproducible.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    with open(SCHEMA_SQL, encoding="utf-8") as f:
        cur.executescript(f.read())

    # 1. Load the raw file into staging, exactly as it arrived.
    with open(RAW_CSV, newline="", encoding="utf-8") as f:
        raw_rows = list(csv.DictReader(f))
    cur.executemany(
        "INSERT INTO staging_orders (%s) VALUES (%s)"
        % (", ".join(FIELDS), ", ".join(["?"] * len(FIELDS))),
        [[row.get(field, "") for field in FIELDS] for row in raw_rows],
    )
    con.commit()
    rows = raw_rows
    print("Raw rows in: %d" % len(rows))

    # 2. Trim whitespace from every field.
    changed = 0
    for row in rows:
        for field in FIELDS:
            value = (row.get(field) or "").strip()
            if value != (row.get(field) or ""):
                changed += 1
                break
        for field in FIELDS:
            row[field] = (row.get(field) or "").strip()
    log_rule(cur, "trim_whitespace", changed,
             "leading/trailing spaces removed from all text fields")
    print("Trimmed whitespace on %d rows" % changed)

    # 3. Drop exact duplicate rows (all ten fields identical).
    seen = set()
    kept = []
    dropped = 0
    dup_example = ""
    for row in rows:
        key = tuple(row[field] for field in FIELDS)
        if key in seen:
            dropped += 1
            if not dup_example:
                dup_example = "order %s" % (row["order_id"] or "(no id)")
            continue
        seen.add(key)
        kept.append(row)
    rows = kept
    log_rule(cur, "drop_exact_duplicates", dropped, dup_example)
    print("Dropped %d exact duplicate rows" % dropped)

    # 4. Drop rows missing order_id or customer_name. Nothing to join on.
    kept = []
    dropped = 0
    drop_example = ""
    for row in rows:
        if not row["order_id"] or not row["customer_name"]:
            dropped += 1
            if not drop_example:
                missing = "order_id" if not row["order_id"] else "customer_name"
                drop_example = "missing %s, product %s" % (missing, row["product"])
            continue
        kept.append(row)
    rows = kept
    log_rule(cur, "drop_missing_order_id_or_customer_name", dropped, drop_example)
    print("Dropped %d rows missing order_id or customer_name" % dropped)

    # 5. Parse dates into YYYY-MM-DD. Drop rows with unparseable dates.
    kept = []
    dropped = 0
    drop_example = ""
    for row in rows:
        parsed = parse_date(row["order_date"])
        if parsed is None:
            dropped += 1
            if not drop_example:
                drop_example = "bad date value: %r" % row["order_date"]
            continue
        row["order_date"] = parsed
        kept.append(row)
    rows = kept
    log_rule(cur, "drop_unparseable_dates", dropped, drop_example)
    print("Dropped %d rows with unparseable dates" % dropped)

    # 6. Drop rows where quantity is not a number or is zero or negative.
    kept = []
    dropped = 0
    drop_example = ""
    for row in rows:
        qty = clean_quantity(row["quantity"])
        if qty is None or qty <= 0:
            dropped += 1
            if not drop_example:
                drop_example = "quantity value: %r" % row["quantity"]
            continue
        row["quantity"] = qty
        kept.append(row)
    rows = kept
    log_rule(cur, "drop_non_positive_quantity", dropped, drop_example)
    print("Dropped %d rows with quantity <= 0" % dropped)

    # 7. Clean unit prices: strip Rs. and commas, cast to a number.
    # A row counts as changed only if its raw value actually carried
    # Rs. or commas. Plain numbers like 4148 need no cleaning.
    changed = 0
    dropped = 0
    drop_example = ""
    kept = []
    for row in rows:
        raw_price = row["unit_price"]
        price = clean_price(raw_price)
        if price is None:
            dropped += 1
            if not drop_example:
                drop_example = "price value: %r" % raw_price
            continue
        if "Rs" in raw_price or "," in raw_price:
            changed += 1
        row["unit_price"] = price
        kept.append(row)
    rows = kept
    log_rule(cur, "clean_unit_price", changed,
             "Rs. and commas stripped; %d unparseable prices dropped" % dropped)
    print("Cleaned prices on %d rows, dropped %d unparseable" % (changed, dropped))

    # 8. Standardise city names to Islamabad, Rawalpindi, Lahore, Karachi.
    changed = 0
    for row in rows:
        key = row["city"].strip().lower()
        standard = CITY_MAP.get(key, title_case(row["city"]))
        if standard != row["city"]:
            changed += 1
        row["city"] = standard
    log_rule(cur, "standardise_city_names", changed,
             "e.g. Isb, RWP and KARACHI mapped to canonical names")
    print("Standardised city names on %d rows" % changed)

    # 9. Standardise product names to Title Case.
    changed = 0
    for row in rows:
        standard = title_case(row["product"])
        if standard != row["product"]:
            changed += 1
        row["product"] = standard
    log_rule(cur, "standardise_product_names", changed,
             "e.g. wireless mouse and WIRELESS MOUSE became Wireless Mouse")
    print("Standardised product names on %d rows" % changed)

    # 10. Validate emails with a simple regex. Blank the invalid ones.
    changed = 0
    blank_example = ""
    for row in rows:
        email = row["email"]
        if email and not EMAIL_RE.match(email):
            changed += 1
            if not blank_example:
                blank_example = "invalid email blanked: %r" % email
            row["email"] = ""
    log_rule(cur, "blank_invalid_emails", changed, blank_example)
    print("Blanked %d invalid emails" % changed)

    # 11. Fill missing payment_method with Unknown, and map the rest to
    # their canonical spelling. A plain title-case would turn JazzCash
    # into Jazzcash, so known methods are matched by lowercase instead.
    changed = 0
    for row in rows:
        payment = row["payment_method"]
        if not payment:
            row["payment_method"] = "Unknown"
            changed += 1
        else:
            standard = PAYMENT_MAP.get(payment.lower(), title_case(payment))
            if standard != payment:
                changed += 1
            row["payment_method"] = standard
    log_rule(cur, "fill_missing_payment_method", changed,
             "blank payment_method set to Unknown")
    print("Filled or fixed payment_method on %d rows" % changed)

    # 12. Load customers, one row per person. Same email means same person;
    # without an email, name plus phone identifies the person.
    customer_ids = {}
    customers_loaded = 0
    for row in rows:
        email = row["email"].lower()
        key = email if email else (row["customer_name"].lower() + "|" + row["phone"])
        if key in customer_ids:
            row["customer_id"] = customer_ids[key]
            continue
        cur.execute(
            "INSERT INTO customers (customer_name, email, phone) VALUES (?, ?, ?)",
            (row["customer_name"], row["email"] or None, row["phone"] or None),
        )
        customer_ids[key] = cur.lastrowid
        row["customer_id"] = cur.lastrowid
        customers_loaded += 1

    # 13. Load orders.
    for row in rows:
        total = round(row["quantity"] * row["unit_price"], 2)
        cur.execute(
            "INSERT INTO orders (order_id, order_date, customer_id, city,"
            " product, quantity, unit_price, total_amount, payment_method)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (row["order_id"], row["order_date"], row["customer_id"],
             row["city"], row["product"], row["quantity"],
             row["unit_price"], total, row["payment_method"]),
        )
    con.commit()

    print("Customers loaded: %d" % customers_loaded)
    print("Clean orders loaded: %d" % len(rows))
    total_revenue = sum(r["quantity"] * r["unit_price"] for r in rows)
    print("Clean total revenue: PKR %s" % format(round(total_revenue, 2), ",.2f"))
    con.close()


if __name__ == "__main__":
    main()
