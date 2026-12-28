"""Reusable reporting queries for FinSight."""

from django.db.models import F, Sum, Window
from django.db.models.functions import Rank, TruncMonth

from .models import Invoice


def top_vendors_per_month(top_n=5, company=None):
    """
    Top N vendors by invoice spend in each month.

    Same result as backend/sql/top_5_vendors_per_month.sql.
    Each row is a dict: month, vendor_id, vendor__name, spend, rnk.
    """
    qs = Invoice.objects.all()
    if company is not None:
        qs = qs.filter(company=company)

    return (
        qs.annotate(month=TruncMonth("invoice_date"))
        # GROUP BY month + vendor (id AND name, so same-named vendors stay separate)
        .values("month", "vendor_id", "vendor__name")
        .annotate(spend=Sum("total"))
        # Rank inside each month; filtering on a window needs Django 4.2+
        .annotate(
            rnk=Window(
                expression=Rank(),
                partition_by=[F("month")],
                order_by=F("spend").desc(),
            )
        )
        .filter(rnk__lte=top_n)
        .order_by("month", "rnk", "vendor__name")
    )
