"""Vues HTTP de l'assistant IA.

La logique Gemini est dans ``quiz.ai`` ; ici on gère uniquement les
formulaires, la session et les redirections.
"""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import ai, services
from .constants import AI_CHAT_KEY, AI_DRAFTS_KEY, AI_PLAN_KEY
from .forms import AiChatForm, AiGenerateForm, AiImportForm, AiStudyForm
from .models import Question


def _guard(request) -> bool:
    """Vérifie que l'IA est configurable et que la session n'abuse pas du service."""
    if not ai.ai_enabled():
        messages.error(
            request,
            "Assistant IA non configuré : ajoutez GOOGLE_API_KEY dans le fichier .env "
            "puis redémarrez le serveur.",
        )
        return False
    try:
        ai.enforce_rate_limit(request.session)
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return False
    return True


def _current_question(session, question_id) -> Question | None:
    """ Renvoie la question courante uniquement si elle appartient à la partie solo. """
    state = services.get_solo_state(session)
    if not state:
        return None
    try:
        question_id = int(question_id)
    except (TypeError, ValueError):
        return None
    if question_id not in state.get("question_ids", []):
        return None
    return get_object_or_404(Question, pk=question_id)


@require_POST
def ai_generate(request):
    form = AiGenerateForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Vérifiez le thème, la difficulté et le nombre de questions.")
        return redirect("quiz:ai_home")
    if not _guard(request):
        return redirect("quiz:ai_home")

    try:
        drafts = ai.generate_questions(
            form.cleaned_data["theme"],
            form.cleaned_data["difficulty"],
            form.cleaned_data["count"],
        )
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:ai_home")

    request.session[AI_DRAFTS_KEY] = drafts
    messages.success(request, f"{len(drafts)} question(s) générée(s). Vérifiez-les avant import.")
    return redirect("quiz:ai_home")


@require_POST
def ai_import(request):
    drafts = request.session.get(AI_DRAFTS_KEY, [])
    form = AiImportForm(request.POST, drafts=drafts)
    if not form.is_valid():
        messages.error(request, "Sélectionnez au moins une question à importer.")
        return redirect("quiz:ai_home")

    indexes = [int(value) for value in form.cleaned_data["selected"] if value.isdigit()]
    selected = [drafts[index] for index in indexes if 0 <= index < len(drafts)]
    if not selected:
        messages.error(request, "Aucune question valide à importer.")
        return redirect("quiz:ai_home")

    created_ids = [
        Question.objects.create(**{**payload, "source": Question.Source.AI}).pk
        for payload in selected
    ]
    request.session.pop(AI_DRAFTS_KEY, None)
    messages.success(request, f"{len(created_ids)} question(s) ajoutée(s) à la base.")

    if form.cleaned_data["play_now"]:
        services.start_solo_round_with_ids(request.session, created_ids)
        return redirect("quiz:quiz_round")
    return redirect("quiz:index")


@require_POST
def ai_chat(request):
    form = AiChatForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Votre message est vide ou trop long.")
        return redirect("quiz:ai_home")
    if not _guard(request):
        return redirect("quiz:ai_home")

    message = form.cleaned_data["message"].strip()
    history = list(request.session.get(AI_CHAT_KEY, []))
    try:
        answer = ai.chat_answer(message, history)
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:ai_home")

    history.extend(
        [
            {"role": "user", "text": message},
            {"role": "assistant", "text": answer},
        ]
    )
    request.session[AI_CHAT_KEY] = history[-12:]
    return redirect("quiz:ai_home")


@require_POST
def ai_clear_chat(request):
    request.session.pop(AI_CHAT_KEY, None)
    messages.info(request, "Conversation effacée.")
    return redirect("quiz:ai_home")


@require_POST
def ai_study_plan(request):
    form = AiStudyForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Vérifiez le sujet et la durée du plan de révision.")
        return redirect("quiz:ai_home")
    if not _guard(request):
        return redirect("quiz:ai_home")

    try:
        request.session[AI_PLAN_KEY] = ai.study_plan(
            form.cleaned_data["theme"], form.cleaned_data["minutes"]
        )
    except ai.AIError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Plan de révision généré.")
    return redirect("quiz:ai_home")


@require_POST
def ai_hint(request):
    question = _current_question(request.session, request.POST.get("question_id"))
    if question is None:
        messages.error(request, "Cette question n'appartient pas à votre partie en cours.")
        return redirect("quiz:quiz_round")
    if not _guard(request):
        return redirect("quiz:quiz_round")

    try:
        hint_text = ai.hint(question)
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:quiz_round")

    state = services.get_solo_state(request.session)
    state["hint"] = hint_text
    services.save_solo_state(request.session, state)
    return redirect("quiz:quiz_round")


@require_POST
def ai_explain(request):
    state = services.get_solo_state(request.session)
    if not state or not state.get("feedback"):
        messages.error(request, "Répondez d'abord à la question pour demander une explication.")
        return redirect("quiz:quiz_round")

    question = _current_question(request.session, request.POST.get("question_id"))
    if question is None:
        messages.error(request, "Cette question n'appartient pas à votre partie en cours.")
        return redirect("quiz:quiz_round")
    if not _guard(request):
        return redirect("quiz:quiz_round")

    answer = next(
        (
            item
            for item in reversed(state.get("answers", []))
            if item.get("question_id") == question.pk
        ),
        None,
    )
    try:
        explanation = ai.explain_answer(question, answer.get("chosen") if answer else None)
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:quiz_round")

    state["feedback"]["ai_explanation"] = explanation
    services.save_solo_state(request.session, state)
    return redirect("quiz:quiz_round")


def ai_home(request):
    """Page de l'assistant IA : génération, tutor et plan de révision."""
    drafts = request.session.get(AI_DRAFTS_KEY, [])
    history = request.session.get(AI_CHAT_KEY, [])
    return render(
        request,
        "quiz/ai.html",
        {
            "ai_enabled": ai.ai_enabled(),
            "model": ai.configured_model(),
            "generate_form": AiGenerateForm(),
            "import_form": AiImportForm(drafts=drafts),
            "chat_form": AiChatForm(),
            "study_form": AiStudyForm(),
            "drafts": drafts,
            "draft_choices": [
                {"index": index, "text": str(payload.get("text", ""))[:120]}
                for index, payload in enumerate(drafts)
            ],
            "chat_history": history,
            "study_plan": request.session.get(AI_PLAN_KEY, ""),
        },
    )
