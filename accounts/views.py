"""
accounts/views.py
-------------------
Signup, login, logout, and profile management.

Login uses Django's built-in LoginView (it handles the safe "?next=" redirect for us).
Logout only accepts POST so another website cannot log a user out with a hidden image.
"""

from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, SignupForm, StyledPasswordChangeForm
from .models import User


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Account created successfully! Please log in.")
        return redirect("login")

    return render(request, "accounts/signup.html", {"form": form})


class CustomLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"Welcome back, {form.get_user().name}!")
        return response


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("login")


@login_required
def profile_view(request):
    # Work on a fresh copy of the user so a failed form never changes request.user
    # (which the navbar displays).
    db_user = User.objects.get(pk=request.user.pk)
    profile_form = ProfileForm(instance=db_user)
    password_form = StyledPasswordChangeForm(user=request.user)

    if request.method == "POST":
        if request.POST.get("form_type") == "password":
            password_form = StyledPasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                # Keeps the user logged in after a password change.
                update_session_auth_hash(request, user)
                messages.success(request, "Password changed successfully.")
                return redirect("profile")
        else:
            profile_form = ProfileForm(request.POST, request.FILES, instance=db_user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "Profile updated successfully.")
                return redirect("profile")

    return render(request, "accounts/profile.html", {
        "user_obj": request.user,
        "profile_form": profile_form,
        "password_form": password_form,
    })
