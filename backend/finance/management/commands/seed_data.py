"""
Fill the database with fake (synthetic) finance data.

Usage:
    python manage.py seed_data                  # 1,000 invoices
    python manage.py seed_data --invoices 200   # fewer invoices
    python manage.py seed_data --reset          # delete ALL finance data first
"""

import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from faker import Faker

from finance.models import (
    BankTransaction,
    Company,
    Document,
    Invoice,
    InvoiceLine,
    ReconciliationMatch,
    Vendor,
)

CENT = Decimal("0.01")
GST_RATE = Decimal("0.18")

ITEMS = {
    "Office supplies": ["Printer paper", "Toner cartridge", "Stationery kit", "Office chair"],
    "IT services": ["Cloud hosting", "Software licence", "IT support hours", "Laptop rental"],
    "Logistics": ["Freight charges", "Courier service", "Warehouse storage", "Packaging"],
    "Utilities": ["Electricity", "Water supply", "Internet broadband", "Generator diesel"],
    "Marketing": ["Social media ads", "Print brochures", "Event booth", "Design work"],
    "Raw materials": ["Steel sheets", "Plastic granules", "Copper wire", "Chemicals"],
    "Consulting": ["Audit services", "Legal advice", "Tax consulting", "Training session"],
}

OTHER_TRANSACTIONS = [
    # (description, sign, min amount, max amount)
    ("CUSTOMER RECEIPT", 1, 20_000, 300_000),
    ("BANK CHARGES", -1, 50, 800),
    ("SALARY BATCH", -1, 200_000, 600_000),
    ("OFFICE RENT", -1, 50_000, 120_000),
    ("INTEREST CREDIT", 1, 100, 3_000),
]


def money(value):
    """Round to 2 decimal places, the way accountants do."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


class Command(BaseCommand):
    help = "Create fake companies, vendors, invoices and bank transactions."

    def add_arguments(self, parser):
        parser.add_argument("--invoices", type=int, default=1000, help="Number of normal invoices")
        parser.add_argument("--reset", action="store_true", help="Delete ALL existing finance data first")

    @transaction.atomic
    def handle(self, *args, **options):
        # Same seed = same fake data every run (repeatable)
        Faker.seed(42)
        random.seed(42)
        self.fake = Faker()
        self.today = date.today()

        if options["reset"]:
            self.reset()
        elif Company.objects.exists():
            raise CommandError("Finance data already exists. Run with --reset to delete it and seed again.")

        companies = self.create_companies()
        vendors = self.create_vendors(companies)

        specs = [self.normal_invoice_spec(vendors, n) for n in range(1, options["invoices"] + 1)]
        anomalies = self.anomaly_specs(specs, companies[0])
        invoices = self.save_invoices(specs + anomalies["specs"])

        bank_count = self.create_bank_transactions(companies, invoices)

        self.print_summary(len(companies), len(vendors), invoices, bank_count, anomalies)

    # ------------------------------------------------------------------ reset

    def reset(self):
        """Delete children before parents, because of on_delete=PROTECT."""
        for model in [ReconciliationMatch, InvoiceLine, Invoice, BankTransaction, Document, Vendor, Company]:
            model.objects.all().delete()
        self.stdout.write(self.style.WARNING("Deleted existing finance data."))

    # ------------------------------------------------------- companies/vendors

    def create_companies(self):
        companies = [Company(name=f"{self.fake.unique.company()} Pvt Ltd", base_currency="INR") for _ in range(2)]
        return Company.objects.bulk_create(companies)

    def create_vendors(self, companies):
        vendors = []
        for company in companies:
            for _ in range(25):
                vendors.append(
                    Vendor(
                        company=company,
                        name=self.fake.unique.company(),
                        tax_id=self.fake.bothify("##?????####?#Z#").upper(),
                        email=self.fake.company_email(),
                        category=random.choice(list(ITEMS)),
                    )
                )
        vendors = Vendor.objects.bulk_create(vendors)

        # Give each vendor a "size": a few big vendors get most of the spend
        for vendor in vendors:
            vendor.size = min(random.paretovariate(1.2), 15)
        return vendors

    # --------------------------------------------------------------- invoices

    def build_lines(self, category, scale=1.0):
        lines = []
        for line_number in range(1, random.randint(1, 5) + 1):
            quantity = Decimal(random.randint(1, 20))
            unit_price = money(random.uniform(100, 5000) * scale)
            lines.append(
                {
                    "line_number": line_number,
                    "description": random.choice(ITEMS[category]),
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "amount": money(quantity * unit_price),
                }
            )
        return lines

    def normal_invoice_spec(self, vendors, n):
        vendor = random.choices(vendors, weights=[v.size for v in vendors])[0]
        return {
            "vendor": vendor,
            "number": f"INV-{n:05d}",
            "date": self.today - timedelta(days=random.randint(0, 364)),
            "lines": self.build_lines(vendor.category, scale=vendor.size ** 0.5),
        }

    def anomaly_specs(self, normal_specs, company):
        """Plant problems on purpose, so Week 8's anomaly detection has something to find."""
        specs, duplicates, large, spike = [], [], [], []

        # 1. Duplicate invoices: same vendor, same lines, a few days later, slightly changed number
        for original in random.sample(normal_specs, 8):
            number = f"{original['number']}-D"
            specs.append({**original, "number": number, "date": original["date"] + timedelta(days=random.randint(0, 3))})
            duplicates.append(f"{number} (copy of {original['number']})")

        # 2. Unusually large amounts: about 20x the vendor's normal prices
        for i, original in enumerate(random.sample(normal_specs, 5), start=1):
            number = f"INV-L{i:03d}"
            vendor = original["vendor"]
            specs.append({**original, "number": number, "lines": self.build_lines(vendor.category, scale=20 * vendor.size ** 0.5)})
            large.append(number)

        # 3. New vendor spike: a brand-new vendor with many big invoices in the last 2 weeks
        new_vendor = Vendor.objects.create(
            company=company,
            name=f"{self.fake.unique.company()} (new)",
            tax_id=self.fake.bothify("##?????####?#Z#").upper(),
            category="Consulting",
        )
        for i in range(1, 7):
            number = f"NV-{i:03d}"
            specs.append(
                {
                    "vendor": new_vendor,
                    "number": number,
                    "date": self.today - timedelta(days=random.randint(0, 14)),
                    "lines": self.build_lines("Consulting", scale=8),
                }
            )
            spike.append(number)

        return {"specs": specs, "duplicates": duplicates, "large": large, "spike": spike, "new_vendor": new_vendor.name}

    def save_invoices(self, specs):
        invoices = []
        for spec in specs:
            subtotal = sum((line["amount"] for line in spec["lines"]), Decimal("0"))
            tax = money(subtotal * GST_RATE)
            invoices.append(
                Invoice(
                    company=spec["vendor"].company,
                    vendor=spec["vendor"],
                    invoice_number=spec["number"],
                    invoice_date=spec["date"],
                    due_date=spec["date"] + timedelta(days=30),
                    subtotal=subtotal,
                    tax_amount=tax,
                    total=subtotal + tax,
                )
            )
        # bulk_create = a few big INSERTs instead of 1,000 small ones (much faster)
        invoices = Invoice.objects.bulk_create(invoices, batch_size=500)

        lines = [
            InvoiceLine(invoice=invoice, **line)
            for invoice, spec in zip(invoices, specs)
            for line in spec["lines"]
        ]
        InvoiceLine.objects.bulk_create(lines, batch_size=1000)
        return invoices

    # ------------------------------------------------------ bank transactions

    def messy_description(self, vendor_name):
        """Bank statements cut and squash names. Week 6 fuzzy matching must handle this."""
        name = vendor_name.upper()
        return random.choice(
            [
                name,
                name[:18],
                name.replace(" ", "")[:20],
                f"NEFT {name.split()[0]} PAYMENT",
            ]
        )

    def create_bank_transactions(self, companies, invoices):
        transactions = []
        paid_ids, partial_ids = [], []

        for invoice in invoices:
            roll = random.random()
            if roll >= 0.75:
                continue  # about 25% stay unpaid

            if roll < 0.70:
                amount = invoice.total  # full payment
                paid_ids.append(invoice.id)
            else:
                amount = money(invoice.total * Decimal(random.uniform(0.4, 0.9)))  # partial payment
                partial_ids.append(invoice.id)

            # 60% of payments mention the invoice number in the reference
            if random.random() < 0.6:
                reference = f"NEFT/{invoice.invoice_number}"
            else:
                reference = f"NEFT/{self.fake.numerify('##########')}"

            transactions.append(
                BankTransaction(
                    company=invoice.company,
                    transaction_date=min(invoice.invoice_date + timedelta(days=random.randint(0, 45)), self.today),
                    description=self.messy_description(invoice.vendor.name),
                    amount=-amount,  # money OUT, so negative
                    reference=reference,
                )
            )

        # Other transactions that match no invoice: rent, salary, bank charges...
        for _ in range(200):
            description, sign, low, high = random.choice(OTHER_TRANSACTIONS)
            transactions.append(
                BankTransaction(
                    company=random.choice(companies),
                    transaction_date=self.today - timedelta(days=random.randint(0, 364)),
                    description=description,
                    amount=sign * money(random.uniform(low, high)),
                )
            )

        BankTransaction.objects.bulk_create(transactions, batch_size=1000)
        Invoice.objects.filter(id__in=paid_ids).update(status=Invoice.Status.PAID)
        Invoice.objects.filter(id__in=partial_ids).update(status=Invoice.Status.PARTIALLY_PAID)
        return len(transactions)

    # ---------------------------------------------------------------- summary

    def print_summary(self, n_companies, n_vendors, invoices, bank_count, anomalies):
        self.stdout.write(self.style.SUCCESS("Seed data created:"))
        self.stdout.write(f"  Companies:          {n_companies}")
        self.stdout.write(f"  Vendors:            {n_vendors + 1}")
        self.stdout.write(f"  Invoices:           {len(invoices)}")
        self.stdout.write(f"  Invoice lines:      {InvoiceLine.objects.count()}")
        self.stdout.write(f"  Bank transactions:  {bank_count}")
        self.stdout.write(self.style.WARNING("Planted anomalies (for Week 8):"))
        self.stdout.write(f"  Duplicates:   {', '.join(anomalies['duplicates'])}")
        self.stdout.write(f"  Large amounts: {', '.join(anomalies['large'])}")
        self.stdout.write(f"  New vendor spike: {anomalies['new_vendor']} -> {', '.join(anomalies['spike'])}")