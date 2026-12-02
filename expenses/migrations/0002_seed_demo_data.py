"""
Seeds a demo user + sample transactions on first migrate,
matching the convenience of the earlier Flask version.
"""
from django.db import migrations
from datetime import date


def seed_data(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    Transaction = apps.get_model("expenses", "Transaction")

    if User.objects.filter(email="demo@example.com").exists():
        return

    # Use the real manager's create_user so the password gets hashed properly
    # (historical models from apps.get_model don't have custom manager methods,
    # so we hash it manually with Django's password hasher instead).
    from django.contrib.auth.hashers import make_password

    user = User.objects.create(
        name="Demo User",
        email="demo@example.com",
        password=make_password("password123"),
    )

    sample = [
        ("income", "Salary", 55000, date(2026, 9, 1), "Monthly salary"),
        ("income", "Other", 2500, date(2026, 9, 5), "Freelance project"),
        ("expense", "Food", 1200, date(2026, 9, 2), "Groceries"),
        ("expense", "Bills", 3200, date(2026, 9, 3), "Electricity bill"),
        ("expense", "Travel", 850, date(2026, 9, 6), "Cab rides"),
        ("expense", "Shopping", 4200, date(2026, 9, 8), "New shoes"),
        ("expense", "Food", 650, date(2026, 9, 10), "Dinner with friends"),
        ("expense", "Other", 500, date(2026, 9, 11), "Miscellaneous"),
    ]
    for t_type, category, amount, txn_date, note in sample:
        Transaction.objects.create(
            user=user, type=t_type, category=category,
            amount=amount, txn_date=txn_date, note=note,
        )


def unseed_data(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.filter(email="demo@example.com").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("expenses", "0001_initial"),
        ("accounts", "0001_initial"),
    ]
    operations = [
        migrations.RunPython(seed_data, unseed_data),
    ]
