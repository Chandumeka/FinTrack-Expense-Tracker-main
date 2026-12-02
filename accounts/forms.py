"""
accounts/forms.py
-----------------
Django Forms for signup, login and profile management.

Why forms? A Django Form validates the data, cleans it (strips spaces,
lower-cases email, ...), and produces proper error messages. The old views did
all of this by hand with request.POST.get(...), which is easy to get wrong.
"""

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.core.exceptions import ValidationError

from config.form_mixins import BootstrapFormMixin

from .models import User


def _clean_name(value):
    value = " ".join((value or "").split())  # trims and collapses repeated spaces
    if len(value) < 2:
        raise ValidationError("Please enter your full name (at least 2 characters).")
    return value


class SignupForm(BootstrapFormMixin, forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "Create a strong password", "autocomplete": "new-password"}),
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "Re-enter password", "autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("name", "email")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "John Doe", "autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"placeholder": "you@example.com", "autocomplete": "email"}),
        }

    def clean_name(self):
        return _clean_name(self.cleaned_data.get("name"))

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        # The database unique check is case-sensitive, so check case-insensitively here.
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists. Please log in.")
        return email

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The two password fields do not match.")
        elif password1:
            # Runs every validator listed in AUTH_PASSWORD_VALIDATORS (settings.py):
            # minimum length, common passwords, all-numeric, similarity to name/email.
            candidate = User(name=cleaned.get("name", ""), email=cleaned.get("email", ""))
            try:
                password_validation.validate_password(password1, user=candidate)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self, commit=True):
        # create_user() hashes the password properly.
        return User.objects.create_user(
            email=self.cleaned_data["email"],
            name=self.cleaned_data["name"],
            password=self.cleaned_data["password1"],
        )


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    """Django's built-in AuthenticationForm, relabelled for email login."""

    username = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(attrs={"placeholder": "you@example.com", "autofocus": True, "autocomplete": "email"}),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "••••••••", "autocomplete": "current-password"}),
    )

    error_messages = {
        # One generic message, so attackers cannot tell whether an email exists.
        "invalid_login": "Invalid email or password.",
        "inactive": "This account is inactive.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    current_password = forms.CharField(
        label="Current password",
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={"placeholder": "Needed only when changing your email", "autocomplete": "current-password"}),
        help_text="Required when you change your email address.",
    )

    class Meta:
        model = User
        fields = ("name", "email", "profile_picture")
        widgets = {"profile_picture": forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"})}

    def clean_profile_picture(self):
        image = self.cleaned_data.get("profile_picture")
        if image and image.size > 2 * 1024 * 1024:
            raise ValidationError("Profile picture must be 2 MB or smaller.")
        if image and getattr(image, "content_type", "") not in {"image/jpeg", "image/png", "image/webp"}:
            raise ValidationError("Upload a JPG, PNG, or WEBP image.")
        return image

    def clean_name(self):
        return _clean_name(self.cleaned_data.get("name"))

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("That email is already in use by another account.")
        return email

    def clean(self):
        cleaned = super().clean()
        new_email = cleaned.get("email")
        # self.instance still holds the saved (old) values at this point.
        if new_email and new_email != self.instance.email:
            password = cleaned.get("current_password")
            if not password:
                self.add_error("current_password", "Enter your current password to change your email.")
            elif not self.instance.check_password(password):
                self.add_error("current_password", "Current password is incorrect.")
        return cleaned


class StyledPasswordChangeForm(BootstrapFormMixin, PasswordChangeForm):
    """Django's built-in PasswordChangeForm (checks old password + validators) with Bootstrap styling."""
