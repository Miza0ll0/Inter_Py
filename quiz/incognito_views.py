"""Zone « incognito » réservée au personnel : ajout et import de questions.

Cette zone n'apparaît pas dans la navigation publique. Toutes ses vues
exigent un compte `is_staff`, et les suppressions sont limitées aux questions
importées ici pour éviter d'effacer le quiz de démonstration ou les questions IA.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .constants import INCOGNITO_LAST_UPLOAD_KEY
from .forms import DeleteQuestionsForm, QuestionForm, UploadQuestionsForm
from .imports import QuizUploadError, decode_upload, parse_upload
from .models import Question


def _imported_questions():
    return Question.objects.filter(source=Question.Source.IMPORT).order_by("-created_at")


def _page_context(request) -> dict:
    questions = list(_imported_questions()[:100])
    return {
        "question_form": QuestionForm(),
        "upload_form": UploadQuestionsForm(),
        "delete_form": DeleteQuestionsForm(questions=questions),
        "questions": questions,
        "imported_count": _imported_questions().count(),
        "last_upload": request.session.get(INCOGNITO_LAST_UPLOAD_KEY, {}),
    }


@staff_member_required
def incognito_home(request):
    """Tableau de bord privé d'import de questions."""
    return render(request, "quiz/incognito.html", _page_context(request))


@staff_member_required
@require_POST
def incognito_add(request):
    """Ajoute une question saisie manuellement."""
    form = QuestionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Vérifiez les champs du formulaire de question.")
        return redirect("quiz:incognito_home")

    Question.objects.create(**form.cleaned_data, source=Question.Source.IMPORT)
    messages.success(request, "Question ajoutée à la base.")
    return redirect("quiz:incognito_home")


@staff_member_required
@require_POST
def incognito_upload(request):
    """Importe un fichier CSV ou JSON de questions."""
    form = UploadQuestionsForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Sélectionnez un fichier CSV ou JSON.")
        return redirect("quiz:incognito_home")

    uploaded = form.cleaned_data["file"]
    try:
        payloads = parse_upload(decode_upload(uploaded), uploaded.name)
    except QuizUploadError as exc:
        messages.error(request, str(exc))
        return redirect("quiz:incognito_home")

    created = [Question.objects.create(**payload) for payload in payloads]
    request.session[INCOGNITO_LAST_UPLOAD_KEY] = {
        "ids": [question.pk for question in created],
        "filename": uploaded.name[:120],
        "count": len(created),
    }
    messages.success(request, f"{len(created)} question(s) importée(s) depuis {uploaded.name[:80]}.")
    return redirect("quiz:incognito_home")


@staff_member_required
@require_POST
def incognito_delete(request):
    """Supprime les questions importées cochées."""
    form = DeleteQuestionsForm(request.POST, questions=_imported_questions())
    if not form.is_valid():
        messages.error(request, "Sélectionnez au moins une question à supprimer.")
        return redirect("quiz:incognito_home")

    ids = [int(value) for value in form.cleaned_data["selected"] if value.isdigit()]
    deleted, _ = Question.objects.filter(pk__in=ids, source=Question.Source.IMPORT).delete()
    messages.success(request, f"{deleted} question(s) supprimée(s).")
    return redirect("quiz:incognito_home")


@staff_member_required
@require_POST
def incognito_delete_upload(request):
    """Efface le dernier lot importé (commande rapide, sans sélection)."""
    batch = request.session.get(INCOGNITO_LAST_UPLOAD_KEY, {})
    ids = [int(value) for value in batch.get("ids", []) if str(value).isdigit()]
    deleted, _ = Question.objects.filter(pk__in=ids, source=Question.Source.IMPORT).delete()
    request.session.pop(INCOGNITO_LAST_UPLOAD_KEY, None)
    if deleted:
        messages.success(request, f"Dernier import effacé : {deleted} question(s) supprimée(s).")
    else:
        messages.info(request, "Aucun import récent à effacer.")
    return redirect("quiz:incognito_home")
