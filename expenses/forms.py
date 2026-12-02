"""
expenses/forms.py
-----------------
TransactionForm  - one ModelForm used for BOTH adding and editing a transaction.
TransactionFilterForm - validates the GET parameters of the transactions page.
"""

from datetime import date
from decimal import Decimal

from django import forms
from django.utils import timezone

from config.form_mixins import BootstrapFormMixin

from .models import Transaction

MAX_AMOUNT = Decimal("999999999.99")
EARLIEST_DATE = date(2000, 1, 1)


class TransactionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ("type", "category", "amount", "txn_date", "note")
        labels = {
            "txn_date": "Date",
            "amount": "Amount (₹)",
            "note": "Note (optional)",
        }
        widgets = {
            "amount": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "placeholder": "0.00"}),
            "txn_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "note": forms.TextInput(attrs={"placeholder": "e.g. Grocery shopping"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        if not self.instance.pk and "txn_date" not in self.initial:
            self.initial["txn_date"] = timezone.localdate()
        self.fields["type"].initial = "expense"

    # ----- field-level validation -----
    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Amount must be greater than zero.")
        if amount > MAX_AMOUNT:
            raise forms.ValidationError("Amount is too large.")
        return amount

    def clean_txn_date(self):
        txn_date = self.cleaned_data["txn_date"]
        if txn_date > timezone.localdate():
            raise forms.ValidationError("Transaction date cannot be in the future.")
        if txn_date < EARLIEST_DATE:
            raise forms.ValidationError("Transaction date cannot be before 1 January 2000.")
        return txn_date

    def clean_note(self):
        return " ".join(self.cleaned_data.get("note", "").split())

    # ----- cross-field validation -----
    def clean(self):
        cleaned = super().clean()
        txn_type = cleaned.get("type")
        category = cleaned.get("category")
        if txn_type and category:
            allowed = (
                Transaction.INCOME_CATEGORIES if txn_type == "income" else Transaction.EXPENSE_CATEGORIES
            )
            if category not in allowed:
                self.add_error(
                    "category",
                    f"'{category}' is not a valid category for {txn_type}. Choose one of: {', '.join(allowed)}.",
                )
        return cleaned

    def save(self, commit=True):
        # "user" is not a form field, so the logged-in user is attached here;
        # it can never be supplied (or changed) through POST data.
        if self.user is not None:
            self.instance.user = self.user
        return super().save(commit=commit)


class TransactionFilterForm(forms.Form):
    """Validates ?q=&category=&date_from=&date_to=&sort=&order= so bad URLs never cause a server error."""

    SORT_CHOICES = [("date", "Date"), ("amount", "Amount"), ("category", "Category")]
    ORDER_CHOICES = [("asc", "Ascending"), ("desc", "Descending")]

    q = forms.CharField(required=False, max_length=100)
    category = forms.ChoiceField(
        required=False,
        choices=[("All", "All")] + Transaction.CATEGORY_CHOICES,
    )
    date_from = forms.DateField(required=False)
    date_to = forms.DateField(required=False)
    sort = forms.ChoiceField(required=False, choices=SORT_CHOICES)
    order = forms.ChoiceField(required=False, choices=ORDER_CHOICES)

    def clean_q(self):
        return self.cleaned_data.get("q", "").strip()

    def clean(self):
        cleaned = super().clean()
        date_from, date_to = cleaned.get("date_from"), cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            self.add_error("date_to", "'To' date must be on or after the 'From' date.")
        return cleaned
