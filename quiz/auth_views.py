"""Vues d'inscription et de déconnexion."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .forms import SignUpForm


@require_http_methods(["GET", "POST"])
def signup(request):
    """Crée un compte puis connecte immédiatement le nouvel utilisateur."""
    if request.user.is_authenticated:
        return redirect("quiz:ai_home")

    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(
            request, "Compte créé. Votre historique IA est maintenant personnel."
        )
        return redirect("quiz:ai_home")

    return render(request, "registration/signup.html", {"form": form})


@require_POST
def logout_view(request):
    """Déconnecte l'utilisateur (POST uniquement, avec protection CSRF)."""
    logout(request)
    messages.info(request, "Vous êtes déconnecté.")
    return redirect("quiz:index")
