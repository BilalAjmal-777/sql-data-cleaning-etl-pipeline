# generate-raw-data.py
# Builds the deliberately messy raw CSV for this project.
# Run: python3 generate-raw-data.py
# Writes: raw-data/customer-orders-raw.csv
# The mess is intentional. Every problem in the file is a problem the
# ETL pipeline in 02-etl.py has a rule for.

import csv
import os
import random

random.seed(42)

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "raw-data", "customer-orders-raw.csv")

FIRST_NAMES = [
    "Ahmed", "Fatima", "Hassan", "Ayesha", "Usman", "Zainab", "Muhammad",
    "Sana", "Ali", "Maryam", "Bilal", "Hira", "Omar", "Nida", "Hamza",
    "Mahnoor", "Danish", "Iqra", "Saad", "Rabia", "Faisal", "Kiran",
    "Tariq", "Amna", "Shahid", "Laiba", "Imran", "Sadia", "Yasir", "Noor",
]
LAST_NAMES = [
    "Khan", "Malik", "Ali", "Hussain", "Ahmed", "Raza", "Shah", "Tariq",
    "Nawaz", "Farooq", "Asif", "Zahra", "Iqbal", "Siddiqui", "Butt",
    "Chaudhry", "Rana", "Abbas", "Mehmood", "Akhtar",
]

# product, typical unit price in PKR
PRODUCTS = [
    ("Wireless Mouse", 850), ("Bluetooth Headphones", 2450),
    ("Lawn Suit", 3200), ("Kurti", 1850), ("Cricket Bat", 4200),
    ("Tea Set", 2750), ("LED Bulb Pack", 950), ("Power Bank", 3100),
    ("Mobile Cover", 650), ("Wrist Watch", 5400), ("Shalwar Kameez", 3800),
    ("Sneakers", 6500), ("Water Bottle", 750), ("Backpack", 2900),
    ("Sunglasses", 2100), ("Charger Cable", 450), ("Kitchen Set", 6900),
    ("Bed Sheet", 2400), ("Table Lamp", 1750), ("School Bag", 1950),
]

# canonical city -> spellings found in the raw file
CITY_VARIANTS = {
    "Islamabad": ["Islamabad", "islamabad", "ISLAMABAD ", "Isb", "ISB", " islamabad"],
    "Rawalpindi": ["Rawalpindi", "rawalpindi", "Rawalpindi ", "RWP", "rwp", "Pindi"],
    "Lahore": ["Lahore", "lahore", "LAHORE", "Lahore ", "lhr"],
    "Karachi": ["Karachi", "karachi", "KARACHI ", "Khi", "KHI"],
}
CITIES = list(CITY_VARIANTS.keys())

PAYMENTS = ["Cash on Delivery", "JazzCash", "Easypaisa", "Bank Transfer", "Credit Card"]

INVALID_EMAILS = ["bilal@", "no-email", "ahmedgmail.com", "sana@.com", "user@@gmail.com"]
BAD_DATES = ["2024-13-45", "32/01/2024", "not a date", "15-13-2024", ""]

MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def random_date():
    year = random.choice([2024, 2024, 2025])
    month = random.randint(1, 12)
    day = random.randint(1, 28)
    style = random.random()
    if style < 0.40:
        return "%04d-%02d-%02d" % (year, month, day)
    if style < 0.75:
        return "%02d/%02d/%04d" % (day, month, year)
    return "%d %s %04d" % (day, MONTHS_SHORT[month - 1], year)


def random_price(base):
    price = base + random.randint(-100, 100)
    price = max(99, price)
    style = random.random()
    if style < 0.40:
        return "Rs. %s" % format(price, ",")
    if style < 0.65:
        return str(price)
    if style < 0.85:
        return "Rs.%s " % format(price, ",")
    return " %s.00" % format(price, ",")


def random_phone():
    return random.choice([
        "0301-%07d" % random.randint(1000000, 9999999),
        "0321 %07d" % random.randint(1000000, 9999999),
        "0333-%07d" % random.randint(1000000, 9999999),
        "0345%07d" % random.randint(1000000, 9999999),
    ])


def mess_product(name):
    style = random.random()
    if style < 0.40:
        return name.lower()
    if style < 0.55:
        return name.upper()
    return name


def main():
    rows = []
    used_ids = set()
    order_no = 1001

    for _ in range(1000):
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        name = "%s %s" % (first, last)
        product, base_price = random.choice(PRODUCTS)

        order_id = "ORD-%d" % order_no
        order_no += 1
        used_ids.add(order_id)

        email = "%s.%s@gmail.com" % (first.lower(), last.lower())
        row = {
            "order_id": order_id,
            "order_date": random_date(),
            "customer_name": name,
            "email": email,
            "phone": random_phone(),
            "city": random.choice(random.choice(list(CITY_VARIANTS.values()))),
            "product": mess_product(product),
            "quantity": str(random.randint(1, 5)),
            "unit_price": random_price(base_price),
            "payment_method": random.choice(PAYMENTS),
        }

        # --- inject mess, one roll per problem ---
        r = random.random()
        if r < 0.015:
            row["order_id"] = ""
        elif r < 0.025:
            row["customer_name"] = ""
        if random.random() < 0.012:
            row["order_date"] = random.choice(BAD_DATES)
        if random.random() < 0.08:
            row["email"] = ""
        elif random.random() < 0.03:
            row["email"] = random.choice(INVALID_EMAILS)
        if random.random() < 0.06:
            row["phone"] = ""
        if random.random() < 0.03:
            row["quantity"] = random.choice(["0", "-1", "-2"])
        if random.random() < 0.04:
            row["payment_method"] = ""
        if random.random() < 0.15:
            # extra whitespace on a random field
            field = random.choice(["customer_name", "city", "product", "unit_price"])
            row[field] = "  %s  " % row[field].strip()

        rows.append(row)

    # --- exact duplicates: copies of finished rows ---
    for _ in range(50):
        rows.append(dict(random.choice(rows)))

    random.shuffle(rows)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    fields = ["order_id", "order_date", "customer_name", "email", "phone",
              "city", "product", "quantity", "unit_price", "payment_method"]
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("Wrote %d rows to %s" % (len(rows), OUT))


if __name__ == "__main__":
    main()
