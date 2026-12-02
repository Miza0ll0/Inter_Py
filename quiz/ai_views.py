"""Vues HTTP de l'assistant IA.

La logique Gemini est dans ``quiz.ai`` ; ici on gère uniquement les
formulaires, la session et les redirections. Les questions générées sont
enregistrées directement en base : aucune étape d'import n'est nécessaire.
Les fichiers de cours sont analysés puis conservés sous forme de texte borné
dans la session, jamais sur le disque.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Max
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import ai, course_files, services
from .constants import (
    AI_CHAT_KEY,
    AI_COURSE_KEY,
    AI_LAST_BATCH_KEY,
    AI_PLAN_KEY,
    TIMER_DEFAULT,
    TIMER_PREFERENCE_KEY,
)
from .forms import AiChatForm, AiGenerateForm, AiStudyForm, CourseUploadForm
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
    """Renvoie la question courante uniquement si elle appartient à la partie solo."""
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


@login_required
@require_POST
def ai_course_upload(request):
    """Extrait le texte d'un cours et le garde en session pour la génération."""
    form = CourseUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Choisissez un fichier PDF, DOCX, TXT ou MD (5 Mo maximum).")
        return redirect("quiz:ai_home")

    try:
        document = course_files.extract_course(form.cleaned_data["file"])
    except course_files.CourseFileError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:ai_home")

    request.session[AI_COURSE_KEY] = document
    message = (
        f"Cours « {document['name']} » analysé : {document['characters']} caractères extraits."
    )
    if document["truncated"]:
        message += f" Le texte a été limité à {course_files.MAX_TEXT_CHARS} caractères."
    messages.success(request, message)
    return redirect("quiz:ai_home")


@login_required
@require_POST
def ai_course_clear(request):
    """Retire le cours courant de la session."""
    request.session.pop(AI_COURSE_KEY, None)
    messages.info(request, "Fichier de cours retiré.")
    return redirect("quiz:ai_home")


@login_required
@require_POST
def ai_generate(request):
    form = AiGenerateForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Vérifiez le thème, la difficulté et le nombre de questions.")
        return redirect("quiz:ai_home")
    if not _guard(request):
        return redirect("quiz:ai_home")

    course = request.session.get(AI_COURSE_KEY)
    if not isinstance(course, dict):
        course = None
    theme = form.cleaned_data["theme"].strip()
    if not theme and course:
        theme = f"Cours : {str(course.get('name', ''))[:100]}".strip()
    theme = theme or "culture générale"

    options = {}
    if course and course.get("text"):
        options["course_text"] = course["text"]
    try:
        payloads = ai.generate_questions(
            theme,
            form.cleaned_data["difficulty"],
            form.cleaned_data["count"],
            **options,
        )
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:ai_home")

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
    ids = [question.pk for question in created]
    request.session[AI_LAST_BATCH_KEY] = {
        "ids": ids,
        "theme": theme,
        "count": len(ids),
    }
    messages.success(request, f"{len(ids)} question(s) enregistrée(s) directement dans la base.")

    if form.cleaned_data["play_now"]:
        choice = request.session.get(TIMER_PREFERENCE_KEY, TIMER_DEFAULT)
        services.start_solo_round_with_ids(request.session, ids, choice)
        return redirect("quiz:quiz_round")
    return redirect("quiz:ai_home")


@login_required
@require_POST
def ai_delete_batch(request):
    """Supprime la dernière série générée, sans passer par l'admin Django."""
    batch = request.session.get(AI_LAST_BATCH_KEY, {})
    ids = [int(value) for value in batch.get("ids", []) if str(value).isdigit()]
    questions = Question.objects.filter(pk__in=ids, source=Question.Source.AI)
    if not request.user.is_staff:
        questions = questions.filter(created_by=request.user)
    deleted, _ = questions.delete()
    request.session.pop(AI_LAST_BATCH_KEY, None)

    if deleted:
        messages.success(request, f"{deleted} question(s) générée(s) supprimée(s).")
    else:
        messages.info(request, "Aucune question générée récemment à supprimer.")
    return redirect("quiz:ai_home")


@login_required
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


@login_required
@require_POST
def ai_clear_chat(request):
    request.session.pop(AI_CHAT_KEY, None)
    messages.info(request, "Conversation effacée.")
    return redirect("quiz:ai_home")


@login_required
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


@login_required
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


@login_required
@require_POST
def ai_explain(request):
    """Explique ou approfondit la correction de la question en cours.

    Pour une mauvaise réponse (y compris sur une question manuelle ou importée),
    on utilise ``deep_dive`` qui recherche en profondeur la bonne réponse.
    """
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
    chosen = answer.get("chosen") if answer else None
    is_correct = bool(state["feedback"].get("is_correct"))
    mode = request.POST.get("mode", "deep" if not is_correct else "explain")
    try:
        if mode == "deep" or not is_correct:
            explanation = ai.deep_dive(question, chosen, is_correct)
        else:
            explanation = ai.explain_answer(question, chosen)
    except ai.AIError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:quiz_round")

    state["feedback"]["ai_explanation"] = explanation
    state["feedback"]["ai_mode"] = "deep" if mode == "deep" or not is_correct else "explain"
    services.save_solo_state(request.session, state)
    return redirect("quiz:quiz_round")


@login_required
def ai_home(request):
    """Page de l'assistant IA : import de cours, génération, tuteur et révisions."""
    history = request.session.get(AI_CHAT_KEY, [])
    return render(
        request,
        "quiz/ai.html",
        {
            "ai_enabled": ai.ai_enabled(),
            "model": ai.configured_model(),
            "generate_form": AiGenerateForm(),
            "course_form": CourseUploadForm(),
            "chat_form": AiChatForm(),
            "study_form": AiStudyForm(),
            "chat_history": history,
            "study_plan": request.session.get(AI_PLAN_KEY, ""),
            "last_batch": request.session.get(AI_LAST_BATCH_KEY, {}),
            "course_document": request.session.get(AI_COURSE_KEY, {}),
        },
    )


@login_required
def ai_history(request):
    """Historique des questions IA de l'utilisateur (global pour le personnel)."""
    questions = Question.objects.filter(source=Question.Source.AI)
    if not request.user.is_staff:
        questions = questions.filter(created_by=request.user)

    themes = (
        questions.values("theme")
        .annotate(count=Count("id"), latest=Max("created_at"))
        .order_by("-latest", "theme")
    )
    return render(
        request,
        "quiz/ai_history.html",
        {
            "themes": themes,
            "questions": questions.select_related("created_by").order_by("-created_at")[:100],
            "total": questions.count(),
            "is_global": request.user.is_staff,
        },
    )
