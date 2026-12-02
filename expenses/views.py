"""
expenses/views.py
-------------------
Dashboard, transaction CRUD, filtering/search/sort/pagination,
CSV export, and a small JSON API for chart refreshes.

Phase 1 changes: all input now goes through Django forms (see forms.py),
redirects are safe, and invalid filter URLs no longer crash the page.
"""

import csv
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode

from .forms import TransactionFilterForm, TransactionForm
from .models import Transaction
from .utils import safe_redirect_url, sanitize_csv_cell

CATEGORIES = [c[0] for c in Transaction.CATEGORY_CHOICES]


def root_redirect(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")


def _month_labels_and_range(months_back=5):
    """Returns a list of (year, month, label) tuples for the last N months, oldest first."""
    today = timezone.localdate()
    results = []
    y, m = today.year, today.month
    for _ in range(months_back + 1):
        results.append((y, m, date(y, m, 1).strftime("%b %Y")))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    return list(reversed(results))


@login_required
def dashboard_view(request):
    user = request.user
    qs = Transaction.objects.filter(user=user)

    income_total = qs.filter(type="income").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    expense_total = qs.filter(type="expense").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    balance = income_total - expense_total

    category_qs = (
        qs.filter(type="expense")
        .values("category")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    category_labels = [row["category"] for row in category_qs]
    category_values = [float(row["total"]) for row in category_qs]

    # ---- Monthly trend (last 6 months): income vs expense ----
    months = _month_labels_and_range(5)
    trend_labels = [label for (_, _, label) in months]
    trend_income = []
    trend_expense = []
    for (y, m, _label) in months:
        month_qs = qs.filter(txn_date__year=y, txn_date__month=m)
        inc = month_qs.filter(type="income").aggregate(total=Sum("amount"))["total"] or Decimal("0")
        exp = month_qs.filter(type="expense").aggregate(total=Sum("amount"))["total"] or Decimal("0")
        trend_income.append(float(inc))
        trend_expense.append(float(exp))

    recent_transactions = qs[:5]

    return render(request, "expenses/dashboard.html", {
        "income_total": income_total,
        "expense_total": expense_total,
        "balance": balance,
        # Rendered into the page with Django's json_script (safe against XSS).
        "chart_data": {
            "category_labels": category_labels,
            "category_values": category_values,
            "trend_labels": trend_labels,
            "trend_income": trend_income,
            "trend_expense": trend_expense,
        },
        "has_expenses": bool(category_labels),
        "recent_transactions": recent_transactions,
        "add_form": TransactionForm(user=user),
    })


def _filtered_transactions(request):
    """
    Shared filter/search/sort logic used by both the list view and CSV export.

    The GET parameters are validated by TransactionFilterForm. Any invalid
    value is simply ignored (and reported to the user) instead of crashing.
    """
    form = TransactionFilterForm(request.GET)
    form.is_valid()  # fills form.cleaned_data with the VALID fields only
    data = form.cleaned_data

    category = data.get("category") or "All"
    date_from = data.get("date_from")
    date_to = data.get("date_to")
    search = data.get("q") or ""
    sort = data.get("sort") or "date"
    order = data.get("order") or "desc"

    qs = Transaction.objects.filter(user=request.user)
    if category != "All":
        qs = qs.filter(category=category)
    if date_from:
        qs = qs.filter(txn_date__gte=date_from)
    if date_to:
        qs = qs.filter(txn_date__lte=date_to)
    if search:
        qs = qs.filter(Q(note__icontains=search) | Q(category__icontains=search))

    sort_field = {"date": "txn_date", "amount": "amount", "category": "category"}[sort]
    qs = qs.order_by(sort_field, "-id") if order == "asc" else qs.order_by(f"-{sort_field}", "-id")

    filters = {
        "category": category,
        "date_from": date_from.isoformat() if date_from else "",
        "date_to": date_to.isoformat() if date_to else "",
        "search": search,
        "sort": sort,
        "order": order,
    }

    # Query strings rebuilt from VALIDATED values only (used by sort/page/export links).
    filter_params = {}
    if search:
        filter_params["q"] = search
    if category != "All":
        filter_params["category"] = category
    if date_from:
        filter_params["date_from"] = filters["date_from"]
    if date_to:
        filter_params["date_to"] = filters["date_to"]
    sort_params = dict(filter_params)
    if sort != "date" or order != "desc":
        sort_params["sort"] = sort
        sort_params["order"] = order

    return qs, filters, form, urlencode(filter_params), urlencode(sort_params)


@login_required
def transactions_view(request):
    qs, filters, filter_form, filter_qs, querystring = _filtered_transactions(request)

    try:
        page_size = int(request.GET.get("page_size", 10))
    except (TypeError, ValueError):
        page_size = 10
    if page_size not in (10, 20, 50):
        page_size = 10
    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    pagination_params = f"{querystring}&page_size={page_size}" if querystring else f"page_size={page_size}"

    return render(request, "expenses/transactions.html", {
        "page_obj": page_obj,
        "categories": ["All"] + CATEGORIES,
        "filters": filters,
        "filter_form": filter_form,
        "filter_qs": filter_qs,        # filters only (used by sort links)
        "querystring": querystring,    # filters + sort (used by pagination and export)
        "pagination_params": pagination_params,
        "page_size": page_size,
        "add_form": TransactionForm(user=request.user),
    })


@login_required
def export_csv_view(request):
    """Exports the currently filtered transactions as a CSV download."""
    qs, *_ = _filtered_transactions(request)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="transactions.csv"'

    writer = csv.writer(response)
    writer.writerow(["Date", "Type", "Category", "Amount", "Note"])
    for txn in qs:
        writer.writerow([
            txn.txn_date, txn.type, sanitize_csv_cell(txn.category),
            txn.amount, sanitize_csv_cell(txn.note),
        ])
    return response


def _render_transaction_form(request, form, *, is_edit, action_url, next_url):
    return render(request, "expenses/edit_transaction.html", {
        "form": form,
        "is_edit": is_edit,
        "form_action": action_url,
        "next_url": next_url,
    })


@login_required
def add_transaction_view(request):
    next_url = safe_redirect_url(request, default=reverse("dashboard"))
    action_url = reverse("add_transaction")

    if request.method == "POST":
        form = TransactionForm(request.POST, user=request.user)
        if form.is_valid():
            txn = form.save()
            messages.success(request, f"{txn.type.capitalize()} added successfully!")
            return redirect(next_url)
        # Invalid: show the same data again with the error messages.
        return _render_transaction_form(
            request, form, is_edit=False, action_url=action_url, next_url=next_url
        )

    return _render_transaction_form(
        request, TransactionForm(user=request.user),
        is_edit=False, action_url=action_url, next_url=next_url,
    )


@login_required
def edit_transaction_view(request, txn_id):
    # user=request.user means other people's transactions return 404.
    txn = get_object_or_404(Transaction, pk=txn_id, user=request.user)
    action_url = reverse("edit_transaction", args=[txn.pk])

    if request.method == "POST":
        form = TransactionForm(request.POST, instance=txn, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Transaction updated successfully!")
            return redirect("transactions")
    else:
        form = TransactionForm(instance=txn, user=request.user)

    return _render_transaction_form(
        request, form, is_edit=True, action_url=action_url, next_url=reverse("transactions")
    )


@login_required
def delete_transaction_view(request, txn_id):
    txn = get_object_or_404(Transaction, pk=txn_id, user=request.user)
    if request.method == "POST":
        txn.delete()
        messages.info(request, "Transaction deleted.")
    return redirect(safe_redirect_url(request, default=reverse("transactions")))


@login_required
def api_summary_view(request):
    """Small JSON endpoint the dashboard chart can re-fetch without a full reload."""
    qs = Transaction.objects.filter(user=request.user)
    income = qs.filter(type="income").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    expense = qs.filter(type="expense").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    category_qs = qs.filter(type="expense").values("category").annotate(total=Sum("amount"))
    categories = {row["category"]: float(row["total"]) for row in category_qs}

    return JsonResponse({
        "summary": {"income": float(income), "expense": float(expense), "balance": float(income - expense)},
        "categories": categories,
    })
