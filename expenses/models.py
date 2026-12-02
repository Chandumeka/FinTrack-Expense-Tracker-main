"""
expenses/models.py
--------------------
The Transaction model — one row per income or expense entry.
"""

from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Transaction(models.Model):
    TYPE_CHOICES = [
        ("income", "Income"),
        ("expense", "Expense"),
    ]
    CATEGORY_CHOICES = [
        ("Food", "Food"),
        ("Travel", "Travel"),
        ("Bills", "Bills"),
        ("Shopping", "Shopping"),
        ("Salary", "Salary"),
        ("Other", "Other"),
    ]

    # Which categories make sense for each type. These are plain Python
    # constants (not database fields), so they need no migration.
    INCOME_CATEGORIES = ["Salary", "Other"]
    EXPENSE_CATEGORIES = ["Food", "Travel", "Bills", "Shopping", "Other"]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions"
    )
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    txn_date = models.DateField()
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-txn_date", "-id"]
        indexes = [
            models.Index(fields=["user", "txn_date"]),
            models.Index(fields=["user", "category"]),
        ]

    def __str__(self):
        return f"{self.type} · {self.category} · {self.amount} ({self.txn_date})"
