"""Vues HTTP du duel en ligne.

La logique partagée est dans ``quiz.online``. Les pages sont rendues côté
serveur et un script léger interroge l'état pour recharger la vue quand
l'adversaire répond. Aucun WebSocket n'est nécessaire sur Render/gunicorn.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from . import ai, online, services
from .forms import OnlineDuelAiForm, OnlineDuelCreateForm, OnlineDuelJoinForm
from .models import Question


def _wants_json(request) -> bool:
    return (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("accept", "")
    )


@login_required
@require_POST
def create_duel(request):
    """Crée un salon et redirige vers sa salle d'attente."""
    public_themes = services.available_themes(None)
    own_themes = services.available_themes(request.user)
    form = OnlineDuelCreateForm(
        request.POST,
        themes=public_themes,
        own_themes=own_themes,
    )
    if not form.is_valid():
        messages.error(request, "Choisissez un thème valide pour le duel en ligne.")
        return redirect("quiz:index")

    try:
        duel = online.create_duel(
            request.user,
            themes=form.cleaned_data["selected_themes"],
            timer_choice=form.cleaned_data["timer_choice"],
            include_own_ai=form.cleaned_data["use_own_ai"],
        )
    except online.OnlineDuelError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:index")

    if duel is None:
        messages.error(request, "Aucune question publique disponible pour ce thème.")
        return redirect("quiz:index")
    return redirect("quiz:online_duel_room", code=duel.code)


@login_required
@require_POST
def online_duel_ai(request):
    """Génère un thème avec l'IA et ouvre directement le salon de duel."""
    form = OnlineDuelAiForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Vérifiez le thème, la difficulté et le nombre de questions.")
        return redirect("quiz:index")
    if not ai.ai_enabled():
        messages.error(
            request,
            "Assistant IA non configuré : ajoutez GOOGLE_API_KEY côté serveur "
            "puis redémarrez l'application.",
        )
        return redirect("quiz:index")
    try:
        ai.enforce_rate_limit(request.session)
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:index")

    theme = form.cleaned_data["theme"].strip()
    try:
        payloads = ai.generate_questions(
            theme,
            form.cleaned_data["difficulty"],
            form.cleaned_data["count"],
        )
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:index")

    created = [
        Question.objects.create(
            **{
                **payload,
                "theme": theme,
                "source": Question.Source.AI,
                "created_by": request.user,
            }
        )
        for payload in payloads
    ]
    try:
        duel = online.create_duel_with_questions(
            request.user,
            theme,
            [question.pk for question in created],
            form.cleaned_data["timer_choice"],
        )
    except online.OnlineDuelError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:index")

    messages.success(
        request,
        f"{len(created)} question(s) générée(s) : le salon de duel est prêt.",
    )
    return redirect("quiz:online_duel_room", code=duel.code)


@login_required
@require_POST
def join_duel(request):
    """Rejoint un salon existant avec son code."""
    form = OnlineDuelJoinForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Saisissez un code de duel valide.")
        return redirect("quiz:index")

    try:
        duel = online.join_duel(form.cleaned_data["code"], request.user)
    except online.OnlineDuelError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:index")
    return redirect("quiz:online_duel_room", code=duel.code)


@login_required
@require_GET
def duel_room(request, code):
    """Salle d'attente, partie en cours ou résultats, rendus côté serveur."""
    duel = online.get_duel_for_user(code, request.user)
    if duel is None:
        raise Http404("Duel introuvable.")
    state = online.state_for(duel, request.user)
    return render(request, "quiz/online_duel.html", {"state": state})


@login_required
@require_GET
@never_cache
def duel_state(request, code):
    """État JSON utilisé par le polling et par les tests."""
    duel = online.get_duel_for_user(code, request.user)
    if duel is None:
        return JsonResponse({"error": "Duel introuvable."}, status=404)
    try:
        state = online.state_for(duel, request.user)
    except online.OnlineDuelError as exc:
        return JsonResponse({"error": str(exc)}, status=403)
    return JsonResponse(state)


@login_required
@require_POST
def duel_answer(request, code):
    """Enregistre la réponse du joueur courant."""
    duel = online.get_duel_for_user(code, request.user)
    if duel is None:
        if _wants_json(request):
            return JsonResponse({"error": "Duel introuvable."}, status=404)
        raise Http404("Duel introuvable.")

    try:
        online.submit_answer(
            duel,
            request.user,
            request.POST.get("question_id"),
            request.POST.get("choice"),
        )
    except online.OnlineDuelError as exc:
        if _wants_json(request):
            return JsonResponse({"error": str(exc)}, status=400)
        messages.error(request, str(exc))
        return redirect("quiz:online_duel_room", code=duel.code)

    if _wants_json(request):
        duel.refresh_from_db()
        return JsonResponse(online.state_for(duel, request.user))
    return redirect("quiz:online_duel_room", code=duel.code)
