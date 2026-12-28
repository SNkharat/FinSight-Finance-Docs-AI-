from django.db import models


class TimeStampedModel(models.Model):
    """Adds created_at and updated_at to every model that inherits from it."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Company(TimeStampedModel):
    """The business that uses FinSight."""

    name = models.CharField(max_length=200, unique=True)
    base_currency = models.CharField(max_length=3, default="INR")

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name


class Vendor(TimeStampedModel):
    """A supplier who sends invoices to a company."""

    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="vendors")
    name = models.CharField(max_length=200)
    tax_id = models.CharField(max_length=50, blank=True)
    email = models.EmailField(blank=True)
    category = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="uniq_vendor_name_per_company"),
        ]

    def __str__(self):
        return self.name


class Document(TimeStampedModel):
    """An uploaded file: invoice PDF, receipt image, bank statement..."""

    class DocType(models.TextChoices):
        INVOICE = "invoice", "Invoice"
        RECEIPT = "receipt", "Receipt"
        BANK_STATEMENT = "bank_statement", "Bank statement"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PROCESSING = "processing", "Processing"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="documents")
    file = models.FileField(upload_to="documents/%Y/%m/", max_length=255)
    original_filename = models.CharField(max_length=255)
    doc_type = models.CharField(max_length=20, choices=DocType.choices, default=DocType.OTHER)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPLOADED)
    ocr_text = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["company", "status"]),
        ]

    def __str__(self):
        return self.original_filename
    
    


class Invoice(TimeStampedModel):
    """A bill from a vendor."""

    class Status(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PARTIALLY_PAID = "partially_paid", "Partially paid"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="invoices")
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="invoices")
    document = models.OneToOneField(
        Document, on_delete=models.SET_NULL, null=True, blank=True, related_name="invoice"
    )
    invoice_number = models.CharField(max_length=50)
    invoice_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="INR")
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UNPAID)

    class Meta:
        ordering = ["-invoice_date"]
        indexes = [
            models.Index(fields=["company", "invoice_date"]),
            models.Index(fields=["vendor", "invoice_date"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["vendor", "invoice_number"], name="uniq_vendor_invoice_number"),
            models.CheckConstraint(condition=models.Q(total__gte=0), name="invoice_total_not_negative"),
        ]

    def __str__(self):
        return f"{self.invoice_number} ({self.vendor})"


class InvoiceLine(models.Model):
    """One line on an invoice, e.g. '10 x Printer paper @ 250.00'."""

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    line_number = models.PositiveSmallIntegerField()
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["invoice", "line_number"]
        constraints = [
            models.UniqueConstraint(fields=["invoice", "line_number"], name="uniq_invoice_line_number"),
        ]

    def __str__(self):
        return f"{self.invoice.invoice_number} line {self.line_number}"


class BankTransaction(TimeStampedModel):
    """One line on a bank statement. Negative amount = money out, positive = money in."""

    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name="bank_transactions")
    transaction_date = models.DateField()
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    reference = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-transaction_date"]
        indexes = [
            models.Index(fields=["company", "transaction_date"]),
        ]

    def __str__(self):
        return f"{self.transaction_date} {self.amount} {self.description}"


class ReconciliationMatch(TimeStampedModel):
    """Links a bank transaction to the invoice it pays."""

    class MatchType(models.TextChoices):
        EXACT = "exact", "Exact (reference + amount)"
        AMOUNT_DATE = "amount_date", "Amount + date window"
        FUZZY = "fuzzy", "Fuzzy vendor name"
        MANUAL = "manual", "Manual"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="matches")
    bank_transaction = models.ForeignKey(BankTransaction, on_delete=models.CASCADE, related_name="matches")
    match_type = models.CharField(max_length=20, choices=MatchType.choices)
    confidence = models.FloatField(default=1.0)
    matched_amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["invoice", "bank_transaction"], name="uniq_invoice_bank_txn"),
        ]

    def __str__(self):
        return f"{self.invoice} <-> {self.bank_transaction}"