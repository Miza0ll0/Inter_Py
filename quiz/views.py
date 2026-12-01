from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from . import ai, services
from .constants import ROUND_SIZE, TIMER_SECONDS
from .forms import StartDuelForm, StartRoundForm
from .models import Question


def _base_context() -> dict:
    return {"round_size": ROUND_SIZE, "timer_seconds": TIMER_SECONDS}


@require_GET
def index(request):
    return render(
        request,
        "quiz/index.html",
        {**_base_context(), "themes": services.available_themes()},
    )


@require_POST
def start_round(request):
    form = StartRoundForm(request.POST, themes=services.available_themes())
    if not form.is_valid():
        messages.error(request, "Formulaire invalide. Vérifiez le thème sélectionné.")
        return redirect("quiz:index")

    if not services.start_solo_round(request.session, form.cleaned_data["theme"]):
        messages.error(request, "Aucune question disponible pour ce thème.")
        return redirect("quiz:index")

    return redirect("quiz:quiz_round")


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
        return render(request, "quiz/round.html", {"finished": True, "result": result})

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
        {
            "question": question,
            "index": index + 1,
            "total": len(question_ids),
            "feedback": feedback,
            "progress": progress,
            "ai_enabled": ai.ai_enabled(),
            "hint": state.get("hint"),
        },
    )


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


@require_POST
def start_duel(request):
    form = StartDuelForm(request.POST, themes=services.available_themes())
    if not form.is_valid():
        first_error = next(iter(form.errors.values()))[0]
        messages.error(request, first_error)
        return redirect("quiz:index")

    if not services.start_duel(
        request.session,
        form.cleaned_data["player1"],
        form.cleaned_data["player2"],
        form.cleaned_data["theme"],
    ):
        messages.error(request, "Aucune question disponible pour ce thème.")
        return redirect("quiz:index")

    return redirect("quiz:duel_play")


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
            {"finished": True, "result": result, "players": players},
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
        {
            "question": question,
            "index": index + 1,
            "total": len(question_ids),
            "turn": turn,
            "current_player": players[turn],
            "players": players,
            "scores": state["scores"],
            "turn_token": state["turn_token"],
            "progress": round((index + 1) * 100 / len(question_ids), 1),
            **_base_context(),
        },
    )
