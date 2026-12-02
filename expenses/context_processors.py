from .models import Transaction


def category_map(request):
    """Makes the income/expense category lists available to every template (used by the form JavaScript)."""
    return {
        "category_map": {
            "income": Transaction.INCOME_CATEGORIES,
            "expense": Transaction.EXPENSE_CATEGORIES,
        }
    }
