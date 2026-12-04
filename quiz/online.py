"""Logique du duel en ligne.

Le duel local utilise la session Django, ce qui suffit quand les deux joueurs
partagent le même navigateur. Un duel en ligne doit au contraire être partagé
entre deux comptes : l'état est donc persisté en base et consulté par polling.

Les scores et les bonnes réponses ne sont jamais exposés pendant la partie :
``state_for`` les omet tant que le duel n'est pas terminé.
"""

from __future__ import annotations

import math
import secrets
from datetime import timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from . import services
from .constants import ROUND_SIZE, TIMER_CHOICES, timer_seconds
from .models import OnlineDuel, OnlineDuelAnswer, Question

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
CODE_RETRIES = 25
ONLINE_TIMER_DEFAULT = "none"


class OnlineDuelError(Exception):
    """Erreur métier dont le message peut être affiché à l'utilisateur."""


def normalize_code(value: str | None) -> str:
    """Normalise un code saisi (majuscules, sans espaces ni tirets)."""
    return "".join(character for character in str(value or "").upper() if character.isalnum())[:8]


def _new_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def _normalize_timer(timer_choice: str | None) -> str:
    value = str(timer_choice or ONLINE_TIMER_DEFAULT)
    return value if value in dict(TIMER_CHOICES) else ONLINE_TIMER_DEFAULT


def _theme_label(themes: list[str]) -> str:
    """Libellé lisible pour un ou plusieurs thèmes combinés."""
    if not themes:
        return ""
    label = " + ".join(themes)
    return label if len(label) <= 100 else f"{label[:97]}…"


def _selected_themes(theme: str = "", themes: list[str] | None = None) -> list[str]:
    selected: list[str] = []
    for value in [theme, *(themes or [])]:
        value = str(value or "").strip()[:100]
        if value and value not in selected:
            selected.append(value)
    return selected


def _create_duel_row(
    host,
    themes: list[str],
    question_ids: list[int],
    timer_choice: str = ONLINE_TIMER_DEFAULT,
) -> OnlineDuel:
    """Insère le salon en base avec un code unique, en retentant en cas de collision."""
    for _ in range(CODE_RETRIES):
        try:
            with transaction.atomic():
                return OnlineDuel.objects.create(
                    host=host,
                    code=_new_code(),
                    theme=_theme_label(themes),
                    themes=themes,
                    question_ids=question_ids,
                    timer_choice=_normalize_timer(timer_choice),
                )
        except IntegrityError:
            # Collision de code (très rare) : on retente avec un nouveau code.
            continue
    raise OnlineDuelError("Impossible de générer un code de duel. Réessayez.")


def create_duel(
    host,
    theme: str = "",
    themes: list[str] | None = None,
    timer_choice: str = ONLINE_TIMER_DEFAULT,
    include_own_ai: bool = False,
) -> OnlineDuel | None:
    """Crée un salon avec des questions publiques.

    Les questions IA privées du créateur sont exclues par défaut : le second
    joueur ne doit pas voir des questions qui ne lui appartiennent pas. Le
    créateur peut explicitement les inclure (``include_own_ai``) pour jouer un
    thème généré avec l'IA.
    """
    selected = _selected_themes(theme, themes)
    source_user = host if include_own_ai else None
    question_ids = services.pick_question_ids(
        size=ROUND_SIZE,
        user=source_user,
        themes=selected,
    )
    if not question_ids:
        return None
    return _create_duel_row(host, selected, question_ids, timer_choice)


def create_duel_with_questions(
    host,
    theme: str,
    question_ids: list[int],
    timer_choice: str = ONLINE_TIMER_DEFAULT,
) -> OnlineDuel:
    """Crée un salon à partir de questions déjà générées (thème IA)."""
    theme = (theme or "").strip()[:100]
    ids = [int(value) for value in question_ids if str(value).isdigit()]
    if not ids:
        raise OnlineDuelError("Aucune question générée n'est disponible.")
    return _create_duel_row(host, [theme] if theme else [], ids, timer_choice)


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
        duel.question_started_at = (
            timezone.now() if timer_seconds(duel.timer_choice) else None
        )
        duel.save(
            update_fields=(
                "guest",
                "status",
                "started_at",
                "question_started_at",
            )
        )
        return duel


def current_question(duel: OnlineDuel) -> Question | None:
    """Question courante du duel, ou ``None`` si l'index est hors limites."""
    if duel.status != OnlineDuel.Status.ACTIVE:
        return None
    if not 0 <= duel.current_index < len(duel.question_ids):
        return None
    return Question.objects.filter(pk=duel.question_ids[duel.current_index]).first()


def question_deadline(duel: OnlineDuel):
    """Échéance de la question courante, ou ``None`` sans chronomètre."""
    seconds = timer_seconds(duel.timer_choice)
    if not seconds or not duel.question_started_at:
        return None
    return duel.question_started_at + timedelta(seconds=seconds)


def _seconds_left(duel: OnlineDuel) -> int | None:
    deadline = question_deadline(duel)
    if deadline is None:
        return None
    remaining = (deadline - timezone.now()).total_seconds()
    return max(0, math.ceil(remaining))


def _advance_locked(duel: OnlineDuel) -> None:
    """Passe à la question suivante ou termine le duel."""
    duel.current_index += 1
    update_fields = ["current_index"]
    if duel.current_index >= len(duel.question_ids):
        duel.status = OnlineDuel.Status.FINISHED
        duel.finished_at = timezone.now()
        duel.question_started_at = None
        update_fields.extend(("status", "finished_at", "question_started_at"))
    else:
        duel.question_started_at = (
            timezone.now() if timer_seconds(duel.timer_choice) else None
        )
        update_fields.append("question_started_at")
    duel.save(update_fields=update_fields)


def _expire_if_needed(duel: OnlineDuel) -> bool:
    """Enregistre les non-réponses et avance quand le chrono est écoulé.

    La ligne doit déjà être verrouillée par l'appelant. Renvoie ``True`` si la
    question a été expirée.
    """
    if duel.status != OnlineDuel.Status.ACTIVE:
        return False
    deadline = question_deadline(duel)
    if deadline is None or timezone.now() < deadline:
        return False

    question = current_question(duel)
    if question is None:
        return False

    participant_ids = [user_id for user_id in (duel.host_id, duel.guest_id) if user_id]
    answered = set(
        OnlineDuelAnswer.objects.filter(
            duel=duel, question=question, user_id__in=participant_ids
        ).values_list("user_id", flat=True)
    )
    for user_id in participant_ids:
        if user_id not in answered:
            OnlineDuelAnswer.objects.create(
                duel=duel,
                user_id=user_id,
                question=question,
                choice="",
            )
    _advance_locked(duel)
    return True


def _refresh_with_timeout(duel: OnlineDuel) -> OnlineDuel:
    """Verrouille le duel et applique l'expiration du chrono si nécessaire."""
    if duel.status != OnlineDuel.Status.ACTIVE or not timer_seconds(duel.timer_choice):
        return duel
    with transaction.atomic():
        # Pas de select_related("guest") : interdit avec FOR UPDATE sur
        # PostgreSQL à cause du côté nullable du LEFT OUTER JOIN.
        locked = OnlineDuel.objects.select_for_update().get(pk=duel.pk)
        _expire_if_needed(locked)
        return locked


def submit_answer(duel: OnlineDuel, user, question_id, choice) -> OnlineDuel:
    """Enregistre une réponse et fait avancer la partie si les deux ont répondu.

    La ligne du duel est verrouillée pendant l'opération pour que deux réponses
    simultanées ne fassent pas avancer l'index deux fois. Un chrono actif
    transforme les non-réponses en échec dès que l'échéance est dépassée.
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

        if _expire_if_needed(locked):
            raise OnlineDuelError(
                "Le temps est écoulé pour cette question. La partie continue."
            )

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
            _advance_locked(locked)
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

    duel = _refresh_with_timeout(duel)

    total = len(duel.question_ids)
    state: dict[str, Any] = {
        "code": duel.code,
        "status": duel.status,
        "status_label": duel.get_status_display(),
        "theme": duel.theme or "Tous les thèmes",
        "themes": list(duel.themes or []),
        "timer_choice": duel.timer_choice,
        "timer_seconds": timer_seconds(duel.timer_choice),
        "seconds_left": None,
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
                    "seconds_left": _seconds_left(duel),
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
    if answer is None or not answer.choice:
        return {"choice": None, "label": "Pas de réponse", "is_correct": False}
    return {
        "choice": answer.choice,
        "label": dict(question.choices()).get(answer.choice, "—"),
        "is_correct": question.is_correct(answer.choice),
    }
