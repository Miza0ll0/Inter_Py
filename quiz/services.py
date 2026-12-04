"""Logique métier des parties.

Ce module ne dépend pas des vues HTTP : il manipule des dictionnaires
stockés en session et renvoie des objets simples, ce qui le rend testable
indépendamment de Django.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import sample
from typing import Any
from uuid import uuid4

from django.db.models import Q, QuerySet

from .constants import (
    DUEL_SESSION_KEY,
    ROUND_SIZE,
    SOLO_SESSION_KEY,
    TIMER_DEFAULT,
    timer_seconds,
)
from .models import Question


@dataclass(frozen=True)
class AnswerFeedback:
    is_correct: bool
    correct: str
    correct_label: str
    explanation: str


@dataclass(frozen=True)
class RoundResult:
    score: int
    total: int
    percentage: float


@dataclass(frozen=True)
class DuelResult:
    p1: int
    p2: int
    total: int
    p1_pct: float
    p2_pct: float


# ---------------------------------------------------------------------------
# Sélection des questions
# ---------------------------------------------------------------------------
def visible_questions(user=None) -> QuerySet[Question]:
    """Questions visibles : contenu public + questions IA de l'utilisateur.

    Le personnel voit tout. Les questions IA orphelines (anciennes données sans
    propriétaire) restent réservées au personnel pour éviter une fuite entre
    comptes.
    """
    queryset = Question.objects.filter(is_active=True)
    if user is not None and getattr(user, "is_authenticated", False):
        if getattr(user, "is_staff", False):
            return queryset
        return queryset.filter(
            Q(
                created_by__isnull=True,
                source__in=(Question.Source.MANUAL, Question.Source.IMPORT),
            )
            | Q(created_by=user)
        )
    return queryset.filter(
        Q(
            created_by__isnull=True,
            source__in=(Question.Source.MANUAL, Question.Source.IMPORT),
        )
    )


def available_themes(user=None) -> list[str]:
    """Liste triée des thèmes visibles par l'utilisateur."""
    return list(
        visible_questions(user)
        .exclude(theme="")
        .order_by("theme")
        .values_list("theme", flat=True)
        .distinct()
    )


def _active_questions(theme: str = "", user=None) -> QuerySet[Question]:
    queryset = visible_questions(user)
    if theme:
        queryset = queryset.filter(theme=theme)
    return queryset


def pick_question_ids(
    theme: str = "",
    size: int = ROUND_SIZE,
    user=None,
    themes: list[str] | None = None,
) -> list[int]:
    """Tire ``size`` questions visibles, sans dépasser le stock disponible.

    ``themes`` permet de combiner plusieurs thèmes dans une même partie (duel
    en ligne notamment). Un thème unique reste prioritaire pour compatibilité.
    """
    selected = [value.strip() for value in (themes or []) if str(value).strip()]
    if theme:
        selected = [theme]
    queryset = visible_questions(user)
    if selected:
        queryset = queryset.filter(theme__in=selected)
    ids = list(queryset.values_list("id", flat=True))
    if not ids:
        return []
    return sample(ids, min(size, len(ids)))


def evaluate(question: Question, chosen: str | None) -> AnswerFeedback:
    return AnswerFeedback(
        is_correct=question.is_correct(chosen),
        correct=question.correct,
        correct_label=question.correct_label(),
        explanation=question.explanation,
    )


# ---------------------------------------------------------------------------
# Mode solo
# ---------------------------------------------------------------------------
def start_solo_round(
    session, theme: str = "", timer_choice: str = TIMER_DEFAULT, user=None
) -> bool:
    ids = pick_question_ids(theme, user=user)
    if not ids:
        return False
    session[SOLO_SESSION_KEY] = {
        "question_ids": ids,
        "index": 0,
        "answered_index": None,
        "score": 0,
        "theme": theme,
        "answers": [],
        "feedback": None,
        "hint": None,
        "timer_choice": timer_choice,
        "timer_seconds": timer_seconds(timer_choice),
    }
    return True


def start_solo_round_with_ids(
    session, question_ids: list[int], timer_choice: str = TIMER_DEFAULT
) -> bool:
    """Démarre une partie solo à partir d'une liste de questions déjà choisies."""
    if not question_ids:
        return False
    session[SOLO_SESSION_KEY] = {
        "question_ids": list(question_ids),
        "index": 0,
        "answered_index": None,
        "score": 0,
        "theme": "",
        "answers": [],
        "feedback": None,
        "hint": None,
        "timer_choice": timer_choice,
        "timer_seconds": timer_seconds(timer_choice),
    }
    return True


def get_solo_state(session) -> dict[str, Any] | None:
    return session.get(SOLO_SESSION_KEY)


def round_timer_seconds(state: dict[str, Any]) -> int | None:
    """Durée du chrono d'une partie (``None`` si le mode sans chrono est actif)."""
    if "timer_seconds" in state:
        return state["timer_seconds"]
    return timer_seconds(state.get("timer_choice", TIMER_DEFAULT))


def save_solo_state(session, state: dict[str, Any]) -> None:
    session[SOLO_SESSION_KEY] = state


def clear_solo_state(session) -> None:
    session.pop(SOLO_SESSION_KEY, None)


def solo_result(state: dict[str, Any]) -> RoundResult:
    total = len(state["question_ids"])
    score = state["score"]
    return RoundResult(
        score=score,
        total=total,
        percentage=round(score * 100 / total, 1) if total else 0.0,
    )


# ---------------------------------------------------------------------------
# Mode duel
# ---------------------------------------------------------------------------
def start_duel(
    session,
    player1: str,
    player2: str,
    theme: str = "",
    timer_choice: str = TIMER_DEFAULT,
    user=None,
) -> bool:
    ids = pick_question_ids(theme, user=user)
    if not ids:
        return False
    session[DUEL_SESSION_KEY] = {
        "question_ids": ids,
        "index": 0,
        "turn": "p1",
        "turn_token": uuid4().hex,
        "scores": {"p1": 0, "p2": 0},
        "players": {"p1": player1, "p2": player2},
        "theme": theme,
        "timer_choice": timer_choice,
        "timer_seconds": timer_seconds(timer_choice),
    }
    return True


def get_duel_state(session) -> dict[str, Any] | None:
    return session.get(DUEL_SESSION_KEY)


def save_duel_state(session, state: dict[str, Any]) -> None:
    session[DUEL_SESSION_KEY] = state


def clear_duel_state(session) -> None:
    session.pop(DUEL_SESSION_KEY, None)


def record_duel_answer(state: dict[str, Any], is_correct: bool, turn_token: str | None) -> bool:
    """Enregistre une réponse et fait avancer le tour.

    Les deux joueurs répondent à la même question ; l'index n'avance
    qu'une fois que le joueur 2 a répondu. Chaque tour possède un jeton
    unique : un double envoi du même formulaire est donc ignoré.
    """
    if not turn_token or turn_token != state.get("turn_token"):
        return False

    if is_correct:
        state["scores"][state["turn"]] += 1

    if state["turn"] == "p1":
        state["turn"] = "p2"
    else:
        state["turn"] = "p1"
        state["index"] += 1

    state["turn_token"] = uuid4().hex
    return True


def duel_result(state: dict[str, Any]) -> DuelResult:
    total = len(state["question_ids"])
    p1 = state["scores"]["p1"]
    p2 = state["scores"]["p2"]
    return DuelResult(
        p1=p1,
        p2=p2,
        total=total,
        p1_pct=round(p1 * 100 / total, 1) if total else 0.0,
        p2_pct=round(p2 * 100 / total, 1) if total else 0.0,
    )
