import math

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import ai, services
from .constants import (
    ROUND_SIZE,
    TIMER_CHOICES,
    TIMER_DEFAULT,
    TIMER_PREFERENCE_KEY,
    timer_seconds,
)
from .forms import (
    OnlineDuelAiForm,
    OnlineDuelCreateForm,
    OnlineDuelJoinForm,
    StartDuelForm,
    StartRoundForm,
)
from .models import Question

# Questions de la démonstration publique : contenu figé, aucune donnée en base.
DEMO_QUESTIONS = [
    {
        "prompt": "Quelle est la capitale de l'Australie ?",
        "choices": ["Sydney", "Canberra", "Melbourne", "Perth"],
        "correct": 1,
        "explanation": (
            "Canberra a été choisie en 1908 pour départager Sydney et Melbourne, "
            "les deux plus grandes villes du pays."
        ),
    },
    {
        "prompt": "Quel gaz les plantes absorbent-elles pour la photosynthèse ?",
        "choices": ["L'oxygène", "L'azote", "Le dioxyde de carbone", "L'hydrogène"],
        "correct": 2,
        "explanation": (
            "Les plantes captent le dioxyde de carbone (CO₂) et rejettent "
            "de l'oxygène : c'est l'échange gazeux de la photosynthèse."
        ),
    },
    {
        "prompt": "Combien font 7 × 8 ?",
        "choices": ["54", "56", "58", "64"],
        "correct": 1,
        "explanation": "7 × 8 = 56. Astuce : 7 × 8 = 7 × 10 − 7 × 2 = 70 − 14.",
    },
]


def _base_context(timer_choice: str = TIMER_DEFAULT) -> dict:
    """Contexte commun aux pages de jeu et d'accueil."""
    choice = timer_choice if timer_choice in dict(TIMER_CHOICES) else TIMER_DEFAULT
    return {
        "round_size": ROUND_SIZE,
        "timer_choice": choice,
        "timer_seconds": timer_seconds(choice),
        "timer_choices": TIMER_CHOICES,
    }


def _round_context(state: dict, **extra) -> dict:
    return {**_base_context(state.get("timer_choice", TIMER_DEFAULT)), **extra}


def _remember_timer(request, choice: str) -> None:
    """Mémorise le chrono choisi pour les parties lancées depuis l'IA."""
    request.session[TIMER_PREFERENCE_KEY] = choice


def _dashboard_stats(user) -> dict:
    """Chiffres et séries du tableau de bord, limités au contenu visible."""
    questions = services.visible_questions(user)
    total = questions.count()

    theme_rows = list(
        questions.values("theme")
        .annotate(total=Count("id"))
        .order_by("-total", "theme")
    )
    top_rows = theme_rows[:6]
    max_count = max((row["total"] for row in theme_rows), default=0)
    theme_chart = [
        {
            "theme": row["theme"],
            "label": row["theme"] or "Sans thème",
            "count": row["total"],
            "bar_percent": round(row["total"] * 100 / max_count, 1) if max_count else 0,
        }
        for row in top_rows
    ]
    remaining = theme_rows[6:]
    if remaining:
        rest = sum(row["total"] for row in remaining)
        theme_chart.append(
            {
                "theme": None,
                "label": "Autres",
                "count": rest,
                "bar_percent": round(rest * 100 / max_count, 1) if max_count else 0,
            }
        )

    counts_by_difficulty = {
        row["difficulty"]: row["total"]
        for row in questions.values("difficulty").annotate(total=Count("id"))
    }
    circumference = round(2 * math.pi * 42, 2)
    difficulty_chart = []
    offset = 0.0
    for value, label in Question.Difficulty.choices:
        count = counts_by_difficulty.get(value, 0)
        percent = round(count * 100 / total, 1) if total else 0
        dash = round(percent / 100 * circumference, 2)
        difficulty_chart.append(
            {
                "value": value,
                "label": label,
                "count": count,
                "percent": percent,
                "dash": dash,
                "gap": round(circumference - dash, 2),
                "offset": round(-offset, 2),
            }
        )
        offset += dash

    return {
        "total_questions": total,
        "ai_questions": questions.filter(source=Question.Source.AI).count(),
        "theme_chart": theme_chart,
        "difficulty_chart": difficulty_chart,
        "donut_circumference": circumference,
    }


@require_GET
def presentation(request):
    """Page publique et indexable qui présente l'application."""
    return render(
        request,
        "quiz/presentation.html",
        {
            "demo_questions": DEMO_QUESTIONS,
            "round_size": ROUND_SIZE,
            "timer_choices_count": len(TIMER_CHOICES),
        },
    )


@login_required
@require_GET
def index(request):
    preference = request.session.get(TIMER_PREFERENCE_KEY, TIMER_DEFAULT)
    themes = services.available_themes(request.user)
    online_themes = services.available_themes(None)
    return render(
        request,
        "quiz/index.html",
        {
            **_base_context(preference),
            "themes": themes,
            "solo_form": StartRoundForm(
                themes=themes,
                initial={"timer": preference},
                auto_id="id_solo_%s",
            ),
            "duel_form": StartDuelForm(
                themes=themes,
                initial={"timer": preference},
                auto_id="id_duel_%s",
            ),
            "online_form": OnlineDuelCreateForm(
                themes=online_themes,
                own_themes=themes,
                auto_id="id_online_create_%s",
            ),
            "online_ai_form": OnlineDuelAiForm(auto_id="id_online_ai_%s"),
            "online_join_form": OnlineDuelJoinForm(auto_id="id_online_join_%s"),
            "ai_enabled": ai.ai_enabled(),
            **_dashboard_stats(request.user),
        },
    )


@login_required
@require_POST
def start_round(request):
    form = StartRoundForm(request.POST, themes=services.available_themes(request.user))
    if not form.is_valid():
        messages.error(request, "Formulaire invalide. Vérifiez le thème et le chronomètre.")
        return redirect("quiz:index")

    choice = form.cleaned_data["timer"]
    if not services.start_solo_round(
        request.session, form.cleaned_data["theme"], choice, user=request.user
    ):
        messages.error(request, "Aucune question disponible pour ce thème.")
        return redirect("quiz:index")

    _remember_timer(request, choice)
    return redirect("quiz:quiz_round")


@login_required
def quiz_round(request):
    state = services.get_solo_state(request.session)
    if not state:
        messages.info(request, "Démarrez une partie pour commencer.")
        return redirect("quiz:index")

    question_ids = state["question_ids"]
    index = state["index"]

    if index >= len(question_ids):
        result = services.solo_result(state)
        services.clear_solo_state(request.session)
        return render(
            request,
            "quiz/round.html",
            _round_context(state, finished=True, result=result),
        )

    question = get_object_or_404(Question, pk=question_ids[index])
    progress = round((index + 1) * 100 / len(question_ids), 1)
    feedback = state.get("feedback")

    if request.method == "POST":
        if feedback:
            messages.info(request, "Vous avez déjà répondu à cette question.")
            return redirect("quiz:quiz_round")

        chosen = request.POST.get("choice")
        if chosen not in dict(question.choices()):
            messages.error(request, "Choisissez une réponse valide.")
            return redirect("quiz:quiz_round")

        answer = services.evaluate(question, chosen)
        state["feedback"] = {
            "is_correct": answer.is_correct,
            "correct": answer.correct,
            "correct_label": answer.correct_label,
            "explanation": answer.explanation,
        }
        state["answers"].append(
            {
                "question_id": question.pk,
                "chosen": chosen,
                "is_correct": answer.is_correct,
            }
        )
        state["score"] += int(answer.is_correct)
        services.save_solo_state(request.session, state)
        return redirect("quiz:quiz_round")

    return render(
        request,
        "quiz/round.html",
        _round_context(
            state,
            question=question,
            index=index + 1,
            total=len(question_ids),
            feedback=feedback,
            progress=progress,
            ai_enabled=ai.ai_enabled() and request.user.is_authenticated,
            hint=state.get("hint"),
        ),
    )


@login_required
@require_POST
def quiz_round_next(request):
    state = services.get_solo_state(request.session)
    if not state:
        return redirect("quiz:index")

    if not state.get("feedback"):
        messages.warning(request, "Répondez à la question avant de continuer.")
        return redirect("quiz:quiz_round")

    state["index"] += 1
    state["feedback"] = None
    state["hint"] = None
    services.save_solo_state(request.session, state)
    return redirect("quiz:quiz_round")


@login_required
@require_POST
def start_duel(request):
    form = StartDuelForm(request.POST, themes=services.available_themes(request.user))
    if not form.is_valid():
        first_error = next(iter(form.errors.values()))[0]
        messages.error(request, first_error)
        return redirect("quiz:index")

    choice = form.cleaned_data["timer"]
    if not services.start_duel(
        request.session,
        form.cleaned_data["player1"],
        form.cleaned_data["player2"],
        form.cleaned_data["theme"],
        choice,
        user=request.user,
    ):
        messages.error(request, "Aucune question disponible pour ce thème.")
        return redirect("quiz:index")

    _remember_timer(request, choice)
    return redirect("quiz:duel_play")


@login_required
def duel_play(request):
    state = services.get_duel_state(request.session)
    if not state:
        messages.info(request, "Démarrez un duel pour commencer.")
        return redirect("quiz:index")

    question_ids = state["question_ids"]
    index = state["index"]
    players = state["players"]

    if index >= len(question_ids):
        result = services.duel_result(state)
        services.clear_duel_state(request.session)
        return render(
            request,
            "quiz/duel.html",
            _round_context(state, finished=True, result=result, players=players),
        )

    question = get_object_or_404(Question, pk=question_ids[index])

    if request.method == "POST":
        chosen = request.POST.get("choice")
        if chosen not in dict(question.choices()):
            messages.error(request, "Choisissez une réponse valide.")
            return redirect("quiz:duel_play")

        accepted = services.record_duel_answer(
            state,
            question.is_correct(chosen),
            request.POST.get("turn_token"),
        )
        if not accepted:
            messages.info(request, "Ce tour a déjà été joué.")
            return redirect("quiz:duel_play")
        services.save_duel_state(request.session, state)
        return redirect("quiz:duel_play")

    turn = state["turn"]
    return render(
        request,
        "quiz/duel.html",
        _round_context(
            state,
            question=question,
            index=index + 1,
            total=len(question_ids),
            turn=turn,
            current_player=players[turn],
            players=players,
            scores=state["scores"],
            turn_token=state["turn_token"],
            progress=round((index + 1) * 100 / len(question_ids), 1),
        ),
    )
