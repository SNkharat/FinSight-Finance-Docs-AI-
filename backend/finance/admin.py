from django.contrib import admin

from .models import (
    BankTransaction,
    Company,
    Document,
    Invoice,
    InvoiceLine,
    ReconciliationMatch,
    Vendor,
)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ["name", "base_currency", "created_at"]
    search_fields = ["name"]


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ["name", "company", "category", "tax_id", "is_active"]
    list_filter = ["company", "category", "is_active"]
    search_fields = ["name", "tax_id", "email"]


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ["original_filename", "company", "doc_type", "status", "created_at"]
    list_filter = ["doc_type", "status", "company"]
    search_fields = ["original_filename"]


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 1


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["invoice_number", "vendor", "company", "invoice_date", "total", "currency", "status"]
    list_filter = ["status", "company", "currency"]
    search_fields = ["invoice_number", "vendor__name"]
    date_hierarchy = "invoice_date"
    list_select_related = ["vendor", "company"]
    inlines = [InvoiceLineInline]


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ["transaction_date", "description", "amount", "currency", "reference", "company"]
    list_filter = ["company", "currency"]
    search_fields = ["description", "reference"]
    date_hierarchy = "transaction_date"


@admin.register(ReconciliationMatch)
class ReconciliationMatchAdmin(admin.ModelAdmin):
    list_display = ["invoice", "bank_transaction", "match_type", "confidence", "matched_amount"]
    list_filter = ["match_type"]
    list_select_related = ["invoice__vendor", "bank_transaction"]