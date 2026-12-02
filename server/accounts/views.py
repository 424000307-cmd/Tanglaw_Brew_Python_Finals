from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render

from .forms import RegisterForm


def register(request):
    """Customer self-registration. Staff accounts are created by an admin."""
    if request.user.is_authenticated:
        return redirect("menu:list")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Welcome, {user.username}! Your account is ready.")
            return redirect("menu:list")
    else:
        form = RegisterForm()
    return render(request, "accounts/register.html", {"form": form})
