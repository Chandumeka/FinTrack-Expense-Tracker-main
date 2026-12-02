import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Transaction

User = get_user_model()
PASSWORD = "Tr0ub4dor&Horse9"


def make_user(email):
    return User.objects.create_user(email=email, name=email.split("@")[0], password=PASSWORD)


def make_txn(user, **kw):
    data = dict(type="expense", category="Food", amount=Decimal("100.00"),
                txn_date=timezone.localdate(), note="")
    data.update(kw)
    return Transaction.objects.create(user=user, **data)


class TransactionFormTests(TestCase):
    def setUp(self):
        self.user = make_user("a@example.com")
        self.client.force_login(self.user)
        self.url = reverse("add_transaction")
        self.valid = {
            "type": "expense", "category": "Food", "amount": "250.50",
            "txn_date": timezone.localdate().isoformat(), "note": "  Lunch   out ",
        }

    def test_add_valid_transaction(self):
        response = self.client.post(self.url, self.valid)
        self.assertRedirects(response, reverse("dashboard"))
        txn = Transaction.objects.get(user=self.user)
        self.assertEqual(txn.amount, Decimal("250.50"))
        self.assertEqual(txn.note, "Lunch out")  # trimmed

    def assert_rejected(self, field, **overrides):
        data = {**self.valid, **overrides}
        response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 200)
        self.assertIn(field, response.context["form"].errors)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 0)

    def test_rejects_zero_amount(self):
        self.assert_rejected("amount", amount="0")

    def test_rejects_negative_amount(self):
        self.assert_rejected("amount", amount="-5")

    def test_rejects_non_numeric_amount(self):
        self.assert_rejected("amount", amount="abc")

    def test_rejects_huge_amount(self):
        self.assert_rejected("amount", amount="99999999999")

    def test_rejects_future_date(self):
        self.assert_rejected("txn_date", txn_date=(timezone.localdate() + timedelta(days=2)).isoformat())

    def test_rejects_garbage_date(self):
        self.assert_rejected("txn_date", txn_date="not-a-date")

    def test_rejects_very_old_date(self):
        self.assert_rejected("txn_date", txn_date="1980-01-01")

    def test_rejects_unknown_category(self):
        self.assert_rejected("category", category="Gambling")

    def test_rejects_category_not_valid_for_type(self):
        self.assert_rejected("category", type="expense", category="Salary")
        self.assert_rejected("category", type="income", category="Food")

    def test_rejects_unknown_type(self):
        self.assert_rejected("type", type="transfer")

    def test_error_page_keeps_entered_values(self):
        response = self.client.post(self.url, {**self.valid, "amount": "-1"})
        # The page shows back exactly what the user typed, so nothing is lost.
        self.assertContains(response, 'value="  Lunch   out "')

    def test_user_field_cannot_be_forged_through_post(self):
        other = make_user("b@example.com")
        self.client.post(self.url, {**self.valid, "user": other.pk})
        self.assertEqual(Transaction.objects.filter(user=other).count(), 0)
        self.assertEqual(Transaction.objects.filter(user=self.user).count(), 1)

    def test_edit_applies_same_validation(self):
        txn = make_txn(self.user)
        url = reverse("edit_transaction", args=[txn.pk])
        response = self.client.post(url, {**self.valid, "amount": "0"})
        self.assertEqual(response.status_code, 200)
        txn.refresh_from_db()
        self.assertEqual(txn.amount, Decimal("100.00"))

        response = self.client.post(url, {**self.valid, "amount": "75"})
        self.assertRedirects(response, reverse("transactions"))
        txn.refresh_from_db()
        self.assertEqual(txn.amount, Decimal("75"))


class UserIsolationTests(TestCase):
    def setUp(self):
        self.alice = make_user("alice@example.com")
        self.bob = make_user("bob@example.com")
        self.bobs_txn = make_txn(self.bob, note="bob secret", amount=Decimal("999.00"))
        make_txn(self.alice, note="alice lunch", amount=Decimal("10.00"))
        self.client.force_login(self.alice)

    def test_list_shows_only_own_transactions(self):
        response = self.client.get(reverse("transactions"))
        self.assertContains(response, "alice lunch")
        self.assertNotContains(response, "bob secret")

    def test_cannot_edit_other_users_transaction(self):
        url = reverse("edit_transaction", args=[self.bobs_txn.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {
            "type": "expense", "category": "Food", "amount": "1",
            "txn_date": timezone.localdate().isoformat(), "note": "hacked",
        }).status_code, 404)
        self.bobs_txn.refresh_from_db()
        self.assertEqual(self.bobs_txn.note, "bob secret")

    def test_cannot_delete_other_users_transaction(self):
        response = self.client.post(reverse("delete_transaction", args=[self.bobs_txn.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Transaction.objects.filter(pk=self.bobs_txn.pk).exists())

    def test_delete_via_get_does_nothing(self):
        mine = make_txn(self.alice)
        self.client.get(reverse("delete_transaction", args=[mine.pk]))
        self.assertTrue(Transaction.objects.filter(pk=mine.pk).exists())

    def test_delete_own_transaction_via_post(self):
        mine = make_txn(self.alice)
        self.client.post(reverse("delete_transaction", args=[mine.pk]))
        self.assertFalse(Transaction.objects.filter(pk=mine.pk).exists())

    def test_export_contains_only_own_rows(self):
        body = self.client.get(reverse("export_csv")).content.decode()
        self.assertIn("alice lunch", body)
        self.assertNotIn("bob secret", body)

    def test_dashboard_totals_are_per_user(self):
        make_txn(self.alice, type="income", category="Salary", amount=Decimal("500.00"))
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["income_total"], Decimal("500.00"))
        self.assertEqual(response.context["expense_total"], Decimal("10.00"))

    def test_api_summary_is_per_user(self):
        data = self.client.get(reverse("api_summary")).json()
        self.assertEqual(data["summary"]["expense"], 10.0)


class FilterTests(TestCase):
    def setUp(self):
        self.user = make_user("f@example.com")
        self.client.force_login(self.user)
        today = timezone.localdate()
        make_txn(self.user, note="old lunch", txn_date=today - timedelta(days=40))
        make_txn(self.user, note="new taxi", category="Travel", txn_date=today)

    def test_garbage_dates_do_not_crash(self):
        response = self.client.get(reverse("transactions"), {"date_from": "abc", "date_to": "2026-99-99"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Some filters were ignored")
        self.assertContains(response, "old lunch")  # bad filters ignored

    def test_garbage_sort_and_category_do_not_crash(self):
        response = self.client.get(reverse("transactions"), {"sort": "DROP", "order": "x", "category": "Nope"})
        self.assertEqual(response.status_code, 200)

    def test_garbage_page_number_does_not_crash(self):
        self.assertEqual(self.client.get(reverse("transactions"), {"page": "zzz"}).status_code, 200)

    def test_date_range_and_category_filters(self):
        today = timezone.localdate().isoformat()
        response = self.client.get(reverse("transactions"), {"date_from": today})
        self.assertContains(response, "new taxi")
        self.assertNotContains(response, "old lunch")
        response = self.client.get(reverse("transactions"), {"category": "Travel"})
        self.assertContains(response, "new taxi")
        self.assertNotContains(response, "old lunch")

    def test_from_after_to_is_reported(self):
        response = self.client.get(reverse("transactions"), {"date_from": "2026-05-02", "date_to": "2026-05-01"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("date_to", response.context["filter_form"].errors)

    def test_search(self):
        response = self.client.get(reverse("transactions"), {"q": "taxi"})
        self.assertContains(response, "new taxi")
        self.assertNotContains(response, "old lunch")


class SecurityTests(TestCase):
    def setUp(self):
        self.user = make_user("s@example.com")
        self.client.force_login(self.user)

    def test_csv_formula_injection_is_neutralised(self):
        make_txn(self.user, note="=HYPERLINK(\"http://evil\")")
        make_txn(self.user, note="@SUM(1)")
        body = self.client.get(reverse("export_csv")).content.decode()
        rows = list(csv.reader(io.StringIO(body)))
        notes = [r[4] for r in rows[1:]]
        self.assertTrue(all(n.startswith("'") for n in notes), notes)

    def test_add_ignores_external_next_url(self):
        response = self.client.post(reverse("add_transaction"), {
            "type": "expense", "category": "Food", "amount": "5",
            "txn_date": timezone.localdate().isoformat(), "next": "https://evil.example/phish",
        })
        self.assertRedirects(response, reverse("dashboard"))

    def test_add_ignores_external_referer(self):
        response = self.client.post(reverse("add_transaction"), {
            "type": "expense", "category": "Food", "amount": "5",
            "txn_date": timezone.localdate().isoformat(),
        }, HTTP_REFERER="https://evil.example/phish")
        self.assertRedirects(response, reverse("dashboard"))

    def test_add_honours_safe_next_url(self):
        response = self.client.post(reverse("add_transaction"), {
            "type": "expense", "category": "Food", "amount": "5",
            "txn_date": timezone.localdate().isoformat(), "next": reverse("transactions"),
        })
        self.assertRedirects(response, reverse("transactions"))

    def test_delete_ignores_external_referer(self):
        txn = make_txn(self.user)
        response = self.client.post(
            reverse("delete_transaction", args=[txn.pk]), HTTP_REFERER="https://evil.example/"
        )
        self.assertRedirects(response, reverse("transactions"))

    def test_forms_contain_csrf_protection(self):
        from django.test import Client
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.user)
        response = strict.post(reverse("add_transaction"), {"type": "expense"})
        self.assertEqual(response.status_code, 403)


class PageRenderTests(TestCase):
    def test_pages_render_for_logged_in_user(self):
        user = make_user("p@example.com")
        txn = make_txn(user)
        self.client.force_login(user)
        for url in (reverse("dashboard"), reverse("transactions"), reverse("profile"),
                    reverse("add_transaction"), reverse("edit_transaction", args=[txn.pk])):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_login_and_signup_pages_render(self):
        for name in ("login", "signup"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_dashboard_with_no_expenses_renders(self):
        user = make_user("empty@example.com")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
