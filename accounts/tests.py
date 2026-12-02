from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()

STRONG = "Tr0ub4dor&Horse9"


class SignupTests(TestCase):
    def post(self, **overrides):
        data = {
            "name": "Asha Rao", "email": "asha@example.com",
            "password1": STRONG, "password2": STRONG,
        }
        data.update(overrides)
        return self.client.post(reverse("signup"), data)

    def test_signup_creates_user_with_hashed_password(self):
        response = self.post()
        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(email="asha@example.com")
        self.assertNotEqual(user.password, STRONG)
        self.assertTrue(user.check_password(STRONG))

    def test_email_is_lowercased(self):
        self.post(email="Asha@Example.COM")
        self.assertTrue(User.objects.filter(email="asha@example.com").exists())

    def test_short_password_rejected(self):
        response = self.post(password1="Ab1!", password2="Ab1!")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="asha@example.com").exists())

    def test_common_password_rejected(self):
        self.post(password1="password123", password2="password123")
        self.assertFalse(User.objects.filter(email="asha@example.com").exists())

    def test_numeric_password_rejected(self):
        self.post(password1="83947561038", password2="83947561038")
        self.assertFalse(User.objects.filter(email="asha@example.com").exists())

    def test_password_similar_to_email_rejected(self):
        self.post(password1="asha@example.com1", password2="asha@example.com1")
        self.assertFalse(User.objects.filter(email="asha@example.com").exists())

    def test_password_mismatch_rejected(self):
        response = self.post(password2="Different-Pass-77")
        self.assertFormError(response.context["form"], "password2", "The two password fields do not match.")

    def test_invalid_email_rejected(self):
        response = self.post(email="not-an-email")
        self.assertIn("email", response.context["form"].errors)

    def test_duplicate_email_is_case_insensitive(self):
        User.objects.create_user(email="asha@example.com", name="Existing", password=STRONG)
        response = self.post(email="ASHA@example.com")
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(User.objects.filter(email__iexact="asha@example.com").count(), 1)

    def test_blank_name_rejected(self):
        response = self.post(name="   ")
        self.assertIn("name", response.context["form"].errors)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="u@example.com", name="U", password=STRONG)

    def test_login_success(self):
        response = self.client.post(reverse("login"), {"username": "U@Example.com", "password": STRONG})
        self.assertRedirects(response, reverse("dashboard"))

    def test_login_wrong_password_shows_generic_error(self):
        response = self.client.post(reverse("login"), {"username": "u@example.com", "password": "wrong"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid email or password.")

    def test_login_ignores_external_next_url(self):
        response = self.client.post(
            reverse("login") + "?next=https://evil.example/",
            {"username": "u@example.com", "password": STRONG},
        )
        self.assertRedirects(response, reverse("dashboard"))

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)  # still logged in

    def test_logout_post_logs_out(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_protected_pages_redirect_anonymous_users(self):
        for name in ("dashboard", "transactions", "profile"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("login"), response["Location"])


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="u@example.com", name="U Name", password=STRONG)
        self.other = User.objects.create_user(email="other@example.com", name="Other", password=STRONG)
        self.client.force_login(self.user)

    def test_change_name_without_password(self):
        response = self.client.post(reverse("profile"), {
            "form_type": "profile", "name": "New Name", "email": "u@example.com",
        })
        self.assertRedirects(response, reverse("profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.name, "New Name")

    def test_email_change_needs_current_password(self):
        self.client.post(reverse("profile"), {
            "form_type": "profile", "name": "U Name", "email": "new@example.com",
        })
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "u@example.com")

    def test_email_change_with_wrong_password_rejected(self):
        self.client.post(reverse("profile"), {
            "form_type": "profile", "name": "U Name", "email": "new@example.com",
            "current_password": "nope",
        })
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "u@example.com")

    def test_email_change_with_correct_password(self):
        self.client.post(reverse("profile"), {
            "form_type": "profile", "name": "U Name", "email": "new@example.com",
            "current_password": STRONG,
        })
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")

    def test_cannot_take_another_users_email(self):
        response = self.client.post(reverse("profile"), {
            "form_type": "profile", "name": "U Name", "email": "OTHER@example.com",
            "current_password": STRONG,
        })
        self.assertIn("email", response.context["profile_form"].errors)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "u@example.com")

    def test_failed_email_change_does_not_leak_into_navbar_user(self):
        response = self.client.post(reverse("profile"), {
            "form_type": "profile", "name": "U Name", "email": "new@example.com",
            "current_password": "wrong",
        })
        self.assertEqual(response.context["user_obj"].email, "u@example.com")

    def test_password_change_keeps_user_logged_in(self):
        new_password = "Another-Str0ng-Pass!"
        response = self.client.post(reverse("profile"), {
            "form_type": "password", "old_password": STRONG,
            "new_password1": new_password, "new_password2": new_password,
        })
        self.assertRedirects(response, reverse("profile"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_weak_new_password_rejected(self):
        self.client.post(reverse("profile"), {
            "form_type": "password", "old_password": STRONG,
            "new_password1": "12345678", "new_password2": "12345678",
        })
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(STRONG))

    def test_wrong_old_password_rejected(self):
        self.client.post(reverse("profile"), {
            "form_type": "password", "old_password": "wrong",
            "new_password1": "Another-Str0ng-Pass!", "new_password2": "Another-Str0ng-Pass!",
        })
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(STRONG))
