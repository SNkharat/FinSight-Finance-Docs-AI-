# Week 1: Django Models and PostgreSQL

> Week 1 learning notes. Read top to bottom and try the examples.
> Time needed: about 3 to 4 hours of reading and practice, before we build.
>
> **Done when:** you can answer *"top 5 vendors by spend per month"* using **both** the Django ORM **and** raw SQL.

---

## Part A: Django basics

### 1. What is Django?

Django is a Python **web framework**. It gives you ready-made tools so you don't write everything from scratch:

| Django gives you | Without Django you'd write |
|------------------|----------------------------|
| **ORM**: talk to the database using Python classes | SQL strings everywhere |
| **Migrations**: update database tables automatically | `CREATE TABLE` / `ALTER TABLE` by hand |
| **Admin panel**: a free website to view and edit data | Your own admin screens |
| **Auth**: users, passwords, permissions | Password hashing, login logic |

In FinSight, Django is the **core API**: it owns users, companies, vendors, invoices and transactions.

### 2. Project vs App

- A **project** is the whole website. We'll call ours `config` (it holds settings).
- An **app** is one feature area inside it. Big projects have many apps.

```
backend/
├── manage.py            <- command tool: run server, migrations, shell
├── config/              <- the PROJECT (settings, main urls)
│   ├── settings.py
│   └── urls.py
└── finance/             <- an APP (our models live here)
    ├── models.py
    ├── admin.py
    └── migrations/
```

Think of the project as a **shopping mall** and apps as the **shops** inside it.

### 3. The main `manage.py` commands

```bash
python manage.py runserver           # start the dev web server
python manage.py makemigrations      # look at models.py, write a migration file
python manage.py migrate             # apply migration files to the database
python manage.py createsuperuser     # create an admin login
python manage.py shell               # Python shell with Django loaded
python manage.py dbshell             # open psql directly
```

We will run these **inside Docker**: `docker compose exec backend python manage.py migrate`.

---

## Part B: Models (tables in Python)

### 4. A model = a table

A **model** is a Python class. Django turns it into a database **table**.

```python
from django.db import models

class Vendor(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
```

Django creates this table (roughly):

```sql
CREATE TABLE finance_vendor (
    id         BIGSERIAL PRIMARY KEY,   -- Django adds "id" automatically
    name       VARCHAR(200) NOT NULL,
    email      VARCHAR(254) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
```

- Table name = `appname_modelname` → `finance_vendor`
- Each **field** = a **column**
- Each **object** (`Vendor(name="Acme")`) = a **row**

### 5. Common field types

| Field | Use for | FinSight example |
|-------|---------|------------------|
| `CharField(max_length=...)` | Short text | vendor name, invoice number |
| `TextField()` | Long text | OCR text |
| `IntegerField()` | Whole numbers | quantity |
| `DecimalField(max_digits, decimal_places)` | **Money** | invoice total |
| `DateField()` | A date | invoice date |
| `DateTimeField()` | Date + time | uploaded_at |
| `BooleanField()` | True/False | is_active |
| `EmailField()` | Email (with validation) | vendor email |
| `FileField()` | Uploaded files | the PDF |
| `JSONField()` | Flexible data | OCR bounding boxes |

### ⚠️ The money rule: never use `FloatField` for money

```python
>>> 0.1 + 0.2
0.30000000000000004        # float: WRONG for money

>>> from decimal import Decimal
>>> Decimal("0.1") + Decimal("0.2")
Decimal('0.3')             # Decimal: exact
```

Floats cannot store some decimal numbers exactly. In finance, one cent wrong breaks reconciliation. Always:

```python
total = models.DecimalField(max_digits=14, decimal_places=2)
```

`max_digits=14, decimal_places=2` means up to `999,999,999,999.99`.

### 6. Useful field options

| Option | Meaning |
|--------|---------|
| `null=True` | The **database** column may be empty (NULL) |
| `blank=True` | **Forms/validation** allow it to be empty |
| `default=...` | Value used if none is given |
| `unique=True` | No two rows can have the same value |
| `choices=...` | Only allow values from a list |
| `db_index=True` | Create an index on this column (faster search) |

> Rule of thumb: for text fields use `blank=True` (empty string), not `null=True`. For dates and numbers that may be missing, use `null=True, blank=True`.

### 7. Choices: a fixed list of values

```python
class Document(models.Model):
    class DocType(models.TextChoices):
        INVOICE = "invoice", "Invoice"
        RECEIPT = "receipt", "Receipt"
        BANK_STATEMENT = "bank_statement", "Bank statement"
        OTHER = "other", "Other"

    doc_type = models.CharField(max_length=20, choices=DocType.choices, default=DocType.OTHER)
```

The first value (`"invoice"`) is stored in the database. The second (`"Invoice"`) is shown to humans.

---

## Part C: Relationships

Tables connect to each other. This is the most important part of database design.

### 8. The three types

| Type | Meaning | Django | FinSight example |
|------|---------|--------|------------------|
| **One-to-many** | One A has many B | `ForeignKey` | One Vendor → many Invoices |
| **One-to-one** | One A has exactly one B | `OneToOneField` | One Document → one Invoice |
| **Many-to-many** | Many A ↔ many B | `ManyToManyField` | Users ↔ Companies (later) |

### 9. ForeignKey (one-to-many)

```python
class Invoice(models.Model):
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="invoices")
    total = models.DecimalField(max_digits=14, decimal_places=2)
```

In the database this creates a column `vendor_id` that stores the vendor's `id`.

Use it both ways:

```python
invoice.vendor.name          # invoice -> its vendor
vendor.invoices.all()        # vendor -> all its invoices (thanks to related_name)
```

### 10. `on_delete`: what happens when the parent is deleted?

| Option | When the Vendor is deleted... | Use when |
|--------|-------------------------------|----------|
| `CASCADE` | its Invoices are deleted too | child has no meaning alone (InvoiceLine without Invoice) |
| `PROTECT` | deletion is **blocked** with an error | financial records must never vanish silently |
| `SET_NULL` | invoice.vendor becomes NULL (needs `null=True`) | link is optional |

> In finance, prefer `PROTECT` for important records. You don't want deleting a vendor to silently erase 3 years of invoices.

### 11. FinSight's Week 1 data model

```
Company ─┬─< Vendor ───────< Invoice ──────< InvoiceLine
         │                    │   │
         ├─< Document ──1:1───┘   │
         │                        │
         └─< BankTransaction      │
                    │             │
                    └──< ReconciliationMatch >──┘

  ─<  means "one-to-many"     1:1 means "one-to-one"
```

| Model | What it is | Key fields |
|-------|------------|------------|
| **Company** | The business using FinSight | name, base currency |
| **Vendor** | A supplier who sends invoices | company, name, tax id, category |
| **Document** | An uploaded file (PDF, image) | company, file, doc_type, status, ocr_text |
| **Invoice** | A bill from a vendor | vendor, document, number, date, due date, currency, subtotal, tax, total |
| **InvoiceLine** | One line on an invoice | invoice, description, quantity, unit price, amount |
| **BankTransaction** | One line on a bank statement | company, date, description, amount, reference |
| **ReconciliationMatch** | "This payment pays this invoice" | invoice, bank_transaction, match_type, confidence |

**Why is ReconciliationMatch its own table?** One invoice can be paid in two bank transfers, and one transfer can pay two invoices. A separate "link table" handles both cases and also stores *how* it was matched (exact, fuzzy) and *how sure* we are.

---

## Part D: Migrations

### 12. What is a migration?

A migration is a Python file that describes **a change to the database**: "create table", "add column", and so on.

```
You edit models.py
      │
      ▼
makemigrations  ──►  finance/migrations/0001_initial.py   (a plan, committed to Git)
      │
      ▼
migrate         ──►  database tables are created/changed
```

Why not just change the database by hand? Because migrations are:
- **Saved in Git**: everyone (and the cloud server in Week 11) gets the same database structure
- **Ordered**: `0001`, `0002`, `0003`... applied in order
- **Tracked**: Django remembers which ones ran, in the `django_migrations` table

### 13. Example: adding a field later

```python
class Vendor(models.Model):
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=50, blank=True)   # NEW
```

```bash
python manage.py makemigrations   # creates 0002_vendor_category.py
python manage.py migrate          # runs ALTER TABLE ... ADD COLUMN
python manage.py showmigrations   # see which migrations ran ([X] = applied)
python manage.py sqlmigrate finance 0002   # see the SQL Django will run (great for learning!)
```

> Rules: always commit migration files. Never edit a migration that is already merged; create a new one instead.

---

## Part E: The ORM (querying with Python)

### 14. Create, read, update, delete

Open the shell: `python manage.py shell`

```python
from finance.models import Vendor, Invoice

# CREATE
acme = Vendor.objects.create(company=company, name="Acme Supplies")

# READ
Vendor.objects.all()                          # all rows
Vendor.objects.get(id=1)                      # exactly one row (error if 0 or 2+)
Vendor.objects.filter(name__icontains="acme") # rows matching a condition
Vendor.objects.exclude(category="")           # rows NOT matching
Vendor.objects.order_by("-created_at")[:10]   # newest 10

# UPDATE
acme.email = "billing@acme.test"
acme.save()
Vendor.objects.filter(category="").update(category="general")   # many at once

# DELETE
acme.delete()
```

### 15. Lookups: the double underscore `__`

| Lookup | Meaning | SQL |
|--------|---------|-----|
| `total__gt=1000` | greater than | `total > 1000` |
| `total__gte=1000` | greater or equal | `total >= 1000` |
| `name__icontains="acme"` | contains, ignore case | `name ILIKE '%acme%'` |
| `invoice_date__year=2026` | year of a date | `EXTRACT(year ...) = 2026` |
| `invoice_date__range=(a, b)` | between | `BETWEEN a AND b` |
| `vendor__name="Acme"` | **follow a relationship** | `JOIN vendor ...` |
| `status__in=["paid", "due"]` | in a list | `status IN (...)` |

`vendor__name` is magic: Django writes the JOIN for you.

### 16. Aggregation: totals, counts, averages

```python
from django.db.models import Sum, Count, Avg

# One number for all invoices
Invoice.objects.aggregate(total_spend=Sum("total"))
# {'total_spend': Decimal('1523400.50')}

# Group by vendor: spend per vendor
Invoice.objects.values("vendor__name").annotate(spend=Sum("total")).order_by("-spend")
# [{'vendor__name': 'Acme', 'spend': Decimal('82000.00')}, ...]
```

- `aggregate()` → **one** result for the whole table
- `values(...).annotate(...)` → **GROUP BY** the `values` fields

### 17. Grouping by month

```python
from django.db.models.functions import TruncMonth

(Invoice.objects
    .annotate(month=TruncMonth("invoice_date"))
    .values("month")
    .annotate(spend=Sum("total"))
    .order_by("month"))
```

`TruncMonth` turns `2026-03-17` into `2026-03-01`, so all March invoices fall in one group.

### 18. See the SQL the ORM writes

```python
qs = Invoice.objects.filter(total__gt=1000)
print(qs.query)
```

Do this often. It's the fastest way to learn SQL **and** Django together.

### 19. The N+1 problem (a classic performance bug)

```python
# BAD: 1 query for invoices + 1 query PER invoice for its vendor = 101 queries
for inv in Invoice.objects.all()[:100]:
    print(inv.vendor.name)

# GOOD: 1 query with a JOIN
for inv in Invoice.objects.select_related("vendor")[:100]:
    print(inv.vendor.name)

# For "many" sides (invoice -> lines), use prefetch_related: 2 queries total
Invoice.objects.prefetch_related("lines")
```

| Use | When following |
|-----|----------------|
| `select_related` | ForeignKey / OneToOne (the "one" side) |
| `prefetch_related` | reverse FK / ManyToMany (the "many" side) |

---

## Part F: Indexes

### 20. What is an index?

An index is like the **index at the back of a book**. Without it, finding "PostgreSQL" means reading every page. With it, you jump straight to page 142.

Without an index, the database reads **every row** (a "sequential scan"). With one, it jumps to the matching rows.

```python
class Invoice(models.Model):
    ...
    class Meta:
        indexes = [
            models.Index(fields=["company", "invoice_date"]),
            models.Index(fields=["vendor", "invoice_date"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["vendor", "invoice_number"], name="uniq_vendor_invoice_number"),
        ]
```

- **Index**: speeds up searching and sorting on those columns
- **UniqueConstraint**: the database itself refuses duplicates. The same vendor can't send invoice `INV-001` twice. (This also helps catch duplicate invoices in Week 8!)

### 21. When to add an index

✅ Add one for columns you often **filter**, **join** or **sort** on: dates, foreign keys (Django indexes FKs automatically), status.
❌ Don't index everything: each index slows down inserts and uses disk space.

Check if an index is used, in psql:

```sql
EXPLAIN ANALYZE SELECT * FROM finance_invoice WHERE invoice_date >= '2026-01-01';
```

`Seq Scan` = reading everything. `Index Scan` = using the index.

---

## Part G: Raw SQL in psql

The ORM is great, but you **must** know SQL too. Interviews test it, and Week 9's text-to-SQL needs it.

Open psql:

```bash
docker compose exec db psql -U finsight -d finsight
```

Useful psql commands:

| Command | Meaning |
|---------|---------|
| `\dt` | list tables |
| `\d finance_invoice` | describe a table (columns, indexes) |
| `\x` | toggle wide/vertical display |
| `\timing` | show how long queries take |
| `\q` | quit |

### 22. SELECT, WHERE, ORDER BY, LIMIT

```sql
SELECT invoice_number, invoice_date, total
FROM finance_invoice
WHERE total > 1000
ORDER BY total DESC
LIMIT 10;
```

### 23. JOIN: combine tables

```sql
SELECT v.name, i.invoice_number, i.total
FROM finance_invoice i
JOIN finance_vendor v ON v.id = i.vendor_id
WHERE i.invoice_date >= '2026-01-01';
```

| Join | Returns |
|------|---------|
| `JOIN` (INNER) | only rows that match in **both** tables |
| `LEFT JOIN` | **all** rows from the left table, plus matches (NULL if none) |

**LEFT JOIN example (very useful for reconciliation!):** invoices with **no** payment match:

```sql
SELECT i.invoice_number, i.total
FROM finance_invoice i
LEFT JOIN finance_reconciliationmatch m ON m.invoice_id = i.id
WHERE m.id IS NULL;
```

### 24. GROUP BY and HAVING

```sql
-- Spend per vendor, only vendors over 50,000
SELECT v.name, SUM(i.total) AS spend, COUNT(*) AS invoice_count
FROM finance_invoice i
JOIN finance_vendor v ON v.id = i.vendor_id
GROUP BY v.name
HAVING SUM(i.total) > 50000
ORDER BY spend DESC;
```

- `WHERE` filters **rows before** grouping
- `HAVING` filters **groups after** grouping

### 25. Window functions: the "superpower" of SQL

A normal `GROUP BY` **squashes** rows into one per group. A **window function** calculates across a group but **keeps every row**.

```sql
SELECT
    v.name,
    i.invoice_date,
    i.total,
    SUM(i.total) OVER (PARTITION BY v.id ORDER BY i.invoice_date) AS running_total,
    RANK()       OVER (PARTITION BY v.id ORDER BY i.total DESC)    AS rank_in_vendor
FROM finance_invoice i
JOIN finance_vendor v ON v.id = i.vendor_id;
```

| Part | Meaning |
|------|---------|
| `OVER (...)` | "this is a window function" |
| `PARTITION BY v.id` | separate window per vendor (like GROUP BY, without squashing) |
| `ORDER BY ...` | order inside each window |
| `SUM(...) OVER` | running total |
| `RANK()` | 1, 2, 2, 4 (ties share a rank, then skip) |
| `ROW_NUMBER()` | 1, 2, 3, 4 (always unique) |
| `LAG(total)` | the previous row's value (great for "change since last month" in Week 8) |

### 26. CTE (`WITH`): name a sub-query

CTEs make long queries readable, like variables in Python:

```sql
WITH vendor_spend AS (
    SELECT vendor_id, SUM(total) AS spend
    FROM finance_invoice
    GROUP BY vendor_id
)
SELECT v.name, vs.spend
FROM vendor_spend vs
JOIN finance_vendor v ON v.id = vs.vendor_id
ORDER BY vs.spend DESC
LIMIT 5;
```

---

## Part H: Fake data with Faker

### 27. Why fake data?

The roadmap rule: **only synthetic or public data**, never real client documents. **Faker** generates realistic fake names, companies, dates and addresses.

```python
from faker import Faker
fake = Faker()

fake.company()          # 'Johnson, Patel and Wong'
fake.company_email()    # 'billing@johnson.test'
fake.date_between(start_date="-1y", end_date="today")
fake.bothify("INV-####")   # 'INV-4821'
fake.catch_phrase()     # 'Optimized 24/7 middleware'
```

Our seed script will:
- create 1 to 2 companies, about 50 vendors, 1,000 invoices with lines, and bank transactions
- use `Faker.seed(42)`, so every run makes the **same** data (repeatable tests)
- use `bulk_create()` to insert rows in batches, **much** faster than `save()` 1,000 times
- **plant problems on purpose** (duplicate invoices, odd amounts), so Week 8's anomaly detection has something to find

It will run as a Django **management command**: `python manage.py seed_data`.

---

## Part I: The "done when" challenge

> **Task:** "Top 5 vendors by spend per month", in both the ORM and SQL.

This needs: JOIN + GROUP BY month + a window function to rank **inside each month** + filter rank ≤ 5.

Try it yourself first, after we've seeded the data. Hints:
1. Group by **month** and **vendor**, sum the total.
2. Rank vendors **inside each month** by spend (`PARTITION BY month`).
3. Keep only rank ≤ 5.

<details>
<summary>SQL answer (try first!)</summary>

```sql
WITH monthly AS (
    SELECT
        date_trunc('month', i.invoice_date)::date AS month,
        v.name AS vendor,
        SUM(i.total) AS spend
    FROM finance_invoice i
    JOIN finance_vendor v ON v.id = i.vendor_id
    GROUP BY 1, 2
),
ranked AS (
    SELECT *, RANK() OVER (PARTITION BY month ORDER BY spend DESC) AS rnk
    FROM monthly
)
SELECT month, rnk, vendor, spend
FROM ranked
WHERE rnk <= 5
ORDER BY month, rnk;
```

</details>

<details>
<summary>ORM answer (try first!)</summary>

```python
from django.db.models import F, Sum, Window
from django.db.models.functions import Rank, TruncMonth
from finance.models import Invoice

top5 = (
    Invoice.objects
    .annotate(month=TruncMonth("invoice_date"))
    .values("month", "vendor__name")
    .annotate(spend=Sum("total"))
    .annotate(rnk=Window(
        expression=Rank(),
        partition_by=[F("month")],
        order_by=F("spend").desc(),
    ))
    .filter(rnk__lte=5)          # filtering on a window works in Django 4.2+
    .order_by("month", "rnk")
)

for row in top5:
    print(row["month"], row["rnk"], row["vendor__name"], row["spend"])

print(top5.query)   # compare with your SQL!
```

</details>

---

## Practice checklist

- [ ] I can explain project vs app
- [ ] I know why money uses `DecimalField`, not `FloatField`
- [ ] I can explain `ForeignKey`, `OneToOneField` and `on_delete=PROTECT`
- [ ] I can explain what `makemigrations` and `migrate` each do
- [ ] I used `print(qs.query)` to see ORM SQL
- [ ] I know when to use `select_related` vs `prefetch_related`
- [ ] I wrote a JOIN, a LEFT JOIN, a GROUP BY with HAVING, and a window function in psql
- [ ] I used `EXPLAIN ANALYZE` and saw an Index Scan
- [ ] **Done when:** top 5 vendors by spend per month, ORM + SQL

## Self-check quiz

1. What does `python manage.py makemigrations` do, and what does `migrate` do?
2. Why should `Invoice.vendor` use `on_delete=PROTECT` and `InvoiceLine.invoice` use `CASCADE`?
3. What's the difference between `null=True` and `blank=True`?
4. What is the N+1 problem and how do you fix it?
5. What's the difference between `WHERE` and `HAVING`?
6. What does a window function do that `GROUP BY` can't?
7. Why is `ReconciliationMatch` a separate table?

<details>
<summary>Answers</summary>

1. `makemigrations` reads your models and **writes** a migration file (the plan). `migrate` **runs** the plan on the database.
2. Deleting a vendor must not silently delete financial records, so block it. An invoice line has no meaning without its invoice, so delete them together.
3. `null` is about the **database** (can the column be NULL). `blank` is about **validation** (can a form leave it empty).
4. Running one extra query per row when accessing a related object in a loop. Fix it with `select_related` (FK) or `prefetch_related` (reverse/M2M).
5. `WHERE` filters rows before grouping; `HAVING` filters groups after grouping.
6. It calculates across a group of rows (rank, running total, previous value) **without** squashing them into one row.
7. Because the link is many-to-many (one invoice can be paid in several transfers, one transfer can pay several invoices), and the link has its own data: match type and confidence.

</details>

---

**Next step:** once you've read this, we'll build it together on the `feature/week1-django-models` branch:
1. Django project in `backend/`, running in Docker and connected to PostgreSQL
2. The 7 FinSight models + admin panel
3. Migrations
4. The `seed_data` command with Faker
5. The "top 5 vendors" challenge
