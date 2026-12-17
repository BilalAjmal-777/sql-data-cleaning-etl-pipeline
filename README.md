# SQL Data Cleaning and ETL Pipeline

## What this project is

This is a cleaning pipeline for DesiKart, a small Pakistani online store.
The store keeps its orders in a spreadsheet, and the spreadsheet is a mess.
My job here was to take that messy file, clean it with clear rules, and load
the clean result into a SQLite database where it can be analysed.

The pipeline is Python plus SQL. Python does the row by row cleaning, SQL
holds the tables and the views. Everything is plain and readable on purpose.

## The mess in the raw data

The raw file is `raw-data/customer-orders-raw.csv`, 1,050 rows, ten columns:
order_id, order_date, customer_name, email, phone, city, product, quantity,
unit_price and payment_method. The mess in it is the kind of mess I have
seen in real shop data:

- The same order pasted twice, 50 exact duplicate rows.
- 19 rows with no order_id or no customer name at all.
- Dates in three different formats in the same column: 2024-03-15,
  15/03/2024 and 15 Mar 2024. A few dates are not dates at all, like
  32/01/2024 and "not a date".
- City names spelled four or five ways: islamabad, ISLAMABAD, Isb, RWP,
  Pindi, KARACHI, and so on.
- Prices written as "Rs. 1,250", "Rs.1,500", "2,499.50" and plain 1250,
  sometimes with spaces around them.
- Quantities of 0 and even -1 and -2.
- Product names in all lower case or all upper case.
- Emails that are blank, or plain wrong like ahmedgmail.com and bilal@.
- Blank payment methods.
- Extra spaces stuck to the start and end of values.

I made this raw file with `generate-raw-data.py`, so the mess is controlled
and I can rebuild the same file any time. Real shop data is messier than
this, but every problem here is a real problem.

## Cleaning rules, and why each one exists

The pipeline applies the rules in this order. Drops come first, so the
later rules only work on rows that will survive.

| Rule | What it does | Why | Rows affected |
| --- | --- | --- | --- |
| Trim whitespace | Strips leading and trailing spaces from every field | Spaces break matching, so "Isb " and "Isb" look like two cities | 589 |
| Drop exact duplicates | Drops rows where all ten fields match an earlier row | A pasted order counted twice would double the revenue | 50 dropped |
| Drop missing order_id or customer_name | Drops the row | Without an id there is nothing to join on, and without a name there is no customer | 19 dropped |
| Drop unparseable dates | Parses DD/MM/YYYY, YYYY-MM-DD and "12 Jan 2024" into YYYY-MM-DD, drops the rest | A date that cannot be read cannot be trusted in a monthly report | 15 dropped |
| Drop quantity <= 0 | Drops rows with zero, negative or non-numeric quantity | You cannot sell zero or minus one of something | 38 dropped |
| Clean unit prices | Strips "Rs." and commas, casts to a number | "Rs. 1,250" is text, not a number, and it cannot be summed | 661 fixed, 0 dropped |
| Standardise city names | Maps Isb, RWP, Pindi, LHR, Khi and the case variants to Islamabad, Rawalpindi, Lahore, Karachi | Four cities, not fifteen spellings | 646 fixed |
| Standardise product names | Title Case, with LED kept as LED | "wireless mouse" and "WIRELESS MOUSE" are the same product | 507 fixed |
| Blank invalid emails | Checks each email against a simple regex and blanks the ones that fail | A wrong email is worse than a blank one, because it looks usable | 27 blanked |
| Fill missing payment method | Blank becomes "Unknown" | Keeps the order, and marks clearly that we do not know how it was paid | 42 fixed |

Every rule writes one row to the `cleaning_log` table with its count and an
example, so anyone can see exactly what changed and why.

## How to run it

You need Python 3 and the `sqlite3` command line tool. Nothing else.
No pandas, no extra packages.

```bash
# 1. Rebuild the raw file (optional, it is already in raw-data/)
python3 generate-raw-data.py

# 2. Run the pipeline. This deletes etl-orders.db and rebuilds it.
python3 02-etl.py

# 3. Create the views
sqlite3 etl-orders.db < 03-views.sql

# 4. Run the checks
sqlite3 etl-orders.db < 04-checks.sql
```

The pipeline prints a summary as it goes, and `etl-orders.db` is the
finished database.

## Results

These are the real numbers from a fresh run:

- Raw rows in: 1,050
- Rows dropped: 122 (50 duplicates, 19 missing id or name, 15 bad dates,
  38 bad quantities)
- Clean orders out: 928
- Customers: 542
- Total revenue on clean data: PKR 8,003,099
- Date range: 1 Jan 2024 to 28 Dec 2025, 24 months

Revenue by city:

| City | Orders | Revenue (PKR) |
| --- | --- | --- |
| Karachi | 250 | 2,092,634 |
| Islamabad | 232 | 2,057,382 |
| Lahore | 214 | 1,967,166 |
| Rawalpindi | 232 | 1,885,917 |

Payment methods on clean data: Credit Card 197, Cash on Delivery 180,
JazzCash 176, Bank Transfer 171, Easypaisa 162, Unknown 42.

The checks in `04-checks.sql` all pass: zero duplicate order_ids, zero
NULLs in the critical columns, zero quantities at or below zero, zero bad
dates, zero orders without a customer, and zero cities outside the four
canonical names.

## Decisions I made

- I dropped bad rows instead of guessing values. A guessed date or a
  guessed quantity would make the revenue wrong, and wrong quietly.
- I kept the raw file untouched in a staging table, all TEXT, so anyone
  can compare before and after.
- I matched customers by email when it exists, and by name plus phone
  when it does not. It is simple and it works for this size of data.
- I blanked bad emails instead of deleting the order. The sale still
  happened, only the contact is missing.
- I kept the pipeline in plain Python with the standard library only.
  Anyone can read it without installing anything.

## Limitations

- SQLite has no stored procedures, so the pipeline logic lives in Python
  and only the views live in SQL. In SQL Server or Postgres the same
  steps could be stored procedures.
- The email check is a basic regex. It catches "ahmedgmail.com" but it
  cannot tell whether an address really exists.
- The city mapping only covers four cities. A new spelling, or a fifth
  city, needs a new entry in the map.
- Two customers with the same name and different emails are treated as
  two people, and a typo in a name creates a second customer. Real
  customer matching needs more work.
- The raw data is synthetic. I made the mess with a script, so it is
  controlled. Real data has problems I did not think of here.

## What I learned

- Most of the work in a data job is cleaning, not modelling. Writing the
  rules down first made the code simple.
- Logging every rule with a count turned debugging into reading a table.
  When a number looked wrong, I knew exactly which rule to check.
- Small traps matter. A plain title-case turns JazzCash into Jazzcash
  and LED into Led, so I added a small fix list for words that must keep
  their shape.
- A check script that returns zeros is the fastest way to prove the
  cleaning worked. I run it after every change.
