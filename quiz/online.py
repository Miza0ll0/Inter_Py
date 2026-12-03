"""Logique du duel en ligne.

Le duel local utilise la session Django, ce qui suffit quand les deux joueurs
partagent le même navigateur. Un duel en ligne doit au contraire être partagé
entre deux comptes : l'état est donc persisté en base et consulté par polling.

Les scores et les bonnes réponses ne sont jamais exposés pendant la partie :
``state_for`` les omet tant que le duel n'est pas terminé.
"""

from __future__ import annotations

import secrets
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from . import services
from .constants import ROUND_SIZE
from .models import OnlineDuel, OnlineDuelAnswer, Question

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
CODE_RETRIES = 25


class OnlineDuelError(Exception):
    """Erreur métier dont le message peut être affiché à l'utilisateur."""


def normalize_code(value: str | None) -> str:
    """Normalise un code saisi (majuscules, sans espaces ni tirets)."""
    return "".join(character for character in str(value or "").upper() if character.isalnum())[:8]


def _new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def create_duel(host, theme: str = "") -> OnlineDuel | None:
    """Crée un salon avec des questions publiques.

    Les questions IA privées du créateur sont volontairement exclues : le second
    joueur ne doit pas voir des questions qui ne lui appartiennent pas.
    """
    theme = (theme or "").strip()[:100]
    question_ids = services.pick_question_ids(theme, size=ROUND_SIZE, user=None)
    if not question_ids:
        return None

    for _ in range(CODE_RETRIES):
        try:
            with transaction.atomic():
                return OnlineDuel.objects.create(
                    host=host,
                    code=_new_code(),
                    theme=theme,
                    question_ids=question_ids,
                )
        except IntegrityError:
            # Collision de code (très rare) : on retente avec un nouveau code.
            continue
    raise OnlineDuelError("Impossible de générer un code de duel. Réessayez.")


def get_duel_for_user(code: str, user) -> OnlineDuel | None:
    """Renvoie un duel uniquement si l'utilisateur y participe."""
    if not getattr(user, "is_authenticated", False):
        return None
    normalized = normalize_code(code)
    if not normalized:
        return None
    return (
        OnlineDuel.objects.select_related("host", "guest")
        .filter(code=normalized)
        .filter(Q(host=user) | Q(guest=user))
        .first()
    )


def join_duel(code: str, user) -> OnlineDuel:
    """Fait rejoindre le salon au joueur invité et démarre la partie."""
    normalized = normalize_code(code)
    if not normalized:
        raise OnlineDuelError("Saisissez un code de duel.")

    with transaction.atomic():
        try:
            # Pas de select_related("guest") ici : guest est nullable et
            # PostgreSQL refuse FOR UPDATE sur le côté nullable d'un LEFT OUTER
            # JOIN (SQLite, utilisé en local, ne le détecte pas).
            duel = OnlineDuel.objects.select_for_update().get(code=normalized)
        except OnlineDuel.DoesNotExist as exc:
            raise OnlineDuelError("Aucun duel ne correspond à ce code.") from exc

        if duel.host_id == user.pk:
            raise OnlineDuelError(
                "Vous avez créé ce duel : partagez le code avec un adversaire."
            )
        if duel.guest_id == user.pk:
            return duel
        if duel.status != OnlineDuel.Status.WAITING or duel.guest_id is not None:
            raise OnlineDuelError("Ce duel a déjà commencé ou il est complet.")

        duel.guest = user
        duel.status = OnlineDuel.Status.ACTIVE
        duel.started_at = timezone.now()
        duel.save(update_fields=("guest", "status", "started_at"))
        return duel


def current_question(duel: OnlineDuel) -> Question | None:
    """Question courante du duel, ou ``None`` si l'index est hors limites."""
    if duel.status != OnlineDuel.Status.ACTIVE:
        return None
    if not 0 <= duel.current_index < len(duel.question_ids):
        return None
    return Question.objects.filter(pk=duel.question_ids[duel.current_index]).first()


def submit_answer(duel: OnlineDuel, user, question_id, choice) -> OnlineDuel:
    """Enregistre une réponse et fait avancer la partie si les deux ont répondu.

    La ligne du duel est verrouillée pendant l'opération pour que deux réponses
    simultanées ne fassent pas avancer l'index deux fois.
    """
    try:
        question_id = int(question_id)
    except (TypeError, ValueError):
        raise OnlineDuelError("Question invalide.") from None
    choice = str(choice or "").strip().lower()

    with transaction.atomic():
        # Même précaution que dans join_duel : pas de select_related("guest")
        # avec select_for_update(), interdit sur PostgreSQL à cause du join
        # externe nullable.
        locked = OnlineDuel.objects.select_for_update().get(pk=duel.pk)
        if not locked.is_participant(user):
            raise OnlineDuelError("Vous ne participez pas à ce duel.")
        if locked.status != OnlineDuel.Status.ACTIVE:
            raise OnlineDuelError("Ce duel n'est pas en cours.")

        question = current_question(locked)
        if question is None:
            raise OnlineDuelError("La question courante n'est plus disponible.")

        if question.pk != question_id:
            # Double envoi d'une question déjà répondue : on ignore sans erreur.
            if OnlineDuelAnswer.objects.filter(
                duel=locked, user=user, question_id=question_id
            ).exists():
                return locked
            raise OnlineDuelError("Cette question n'est plus la question courante.")

        if choice not in dict(question.choices()):
            raise OnlineDuelError("Choisissez une réponse valide.")

        if OnlineDuelAnswer.objects.filter(
            duel=locked, user=user, question=question
        ).exists():
            return locked

        OnlineDuelAnswer.objects.create(
            duel=locked,
            user=user,
            question=question,
            choice=choice,
        )

        if _both_answered(locked, question):
            locked.current_index += 1
            update_fields = ["current_index"]
            if locked.current_index >= len(locked.question_ids):
                locked.status = OnlineDuel.Status.FINISHED
                locked.finished_at = timezone.now()
                update_fields.extend(("status", "finished_at"))
            locked.save(update_fields=update_fields)
        return locked


def _both_answered(duel: OnlineDuel, question: Question) -> bool:
    participant_ids = [user_id for user_id in (duel.host_id, duel.guest_id) if user_id]
    return (
        OnlineDuelAnswer.objects.filter(
            duel=duel,
            question=question,
            user_id__in=participant_ids,
        )
        .values("user_id")
        .distinct()
        .count()
        >= 2
    )


def state_for(duel: OnlineDuel, user) -> dict[str, Any]:
    """État complet visible par un participant.

    Pendant la partie, on ne renvoie que la question courante et des indicateurs
    « a répondu ». Aucun score ni champ de correction n'est inclus avant la fin.
    """
    if not duel.is_participant(user):
        raise OnlineDuelError("Vous ne participez pas à ce duel.")

    total = len(duel.question_ids)
    state: dict[str, Any] = {
        "code": duel.code,
        "status": duel.status,
        "status_label": duel.get_status_display(),
        "theme": duel.theme or "Tous les thèmes",
        "host_name": duel.host.username,
        "guest_name": duel.guest.username if duel.guest else None,
        "is_host": duel.host_id == user.pk,
        "total": total,
        "current_index": duel.current_index,
        "question_number": None,
        "question": None,
        "answered": False,
        "opponent_answered": False,
        "my_choice": None,
        "my_choice_label": None,
        "result": None,
    }

    if duel.status == OnlineDuel.Status.ACTIVE:
        question = current_question(duel)
        if question is not None:
            answer = OnlineDuelAnswer.objects.filter(
                duel=duel, user=user, question=question
            ).first()
            opponent = duel.guest if duel.host_id == user.pk else duel.host
            opponent_answered = bool(opponent) and OnlineDuelAnswer.objects.filter(
                duel=duel, user=opponent, question=question
            ).exists()
            labels = dict(question.choices())
            state.update(
                {
                    "question_number": min(duel.current_index + 1, total) if total else None,
                    "question": {
                        "id": question.pk,
                        "text": question.text,
                        "choices": [
                            {"key": key, "label": label}
                            for key, label in question.choices()
                        ],
                    },
                    "answered": answer is not None,
                    "opponent_answered": opponent_answered,
                    "my_choice": answer.choice if answer else None,
                    "my_choice_label": labels.get(answer.choice) if answer else None,
                }
            )
    elif duel.status == OnlineDuel.Status.FINISHED:
        state["result"] = _result_payload(duel)

    return state


def _result_payload(duel: OnlineDuel) -> dict[str, Any]:
    """Scores et correction détaillée, calculés uniquement à la fin."""
    total = len(duel.question_ids)
    questions = {
        question.pk: question
        for question in Question.objects.filter(pk__in=duel.question_ids)
    }
    answers = {
        (answer.user_id, answer.question_id): answer
        for answer in OnlineDuelAnswer.objects.filter(duel=duel)
    }

    review: list[dict[str, Any]] = []
    host_score = 0
    guest_score = 0

    for question_id in duel.question_ids:
        question = questions.get(question_id)
        if question is None:
            continue
        host_answer = _answer_payload(
            question, answers.get((duel.host_id, question_id))
        )
        guest_answer = _answer_payload(
            question,
            answers.get((duel.guest_id, question_id)) if duel.guest_id else None,
        )
        host_score += int(host_answer["is_correct"])
        guest_score += int(guest_answer["is_correct"])
        review.append(
            {
                "id": question_id,
                "text": question.text,
                "choices": [
                    {"key": key, "label": label}
                    for key, label in question.choices()
                ],
                "correct": question.correct,
                "correct_label": question.correct_label(),
                "explanation": question.explanation,
                "host_answer": host_answer,
                "guest_answer": guest_answer,
            }
        )

    if host_score > guest_score:
        winner = "host"
    elif guest_score > host_score:
        winner = "guest"
    else:
        winner = "tie"

    return {
        "host": {
            "name": duel.host.username,
            "score": host_score,
            "percentage": round(host_score * 100 / total, 1) if total else 0.0,
        },
        "guest": {
            "name": duel.guest.username if duel.guest else "—",
            "score": guest_score,
            "percentage": round(guest_score * 100 / total, 1) if total else 0.0,
        },
        "winner": winner,
        "review": review,
    }


def _answer_payload(question: Question, answer: OnlineDuelAnswer | None) -> dict[str, Any]:
    if answer is None:
        return {"choice": None, "label": "Pas de réponse", "is_correct": False}
    return {
        "choice": answer.choice,
        "label": dict(question.choices()).get(answer.choice, "—"),
        "is_correct": question.is_correct(answer.choice),
    }
