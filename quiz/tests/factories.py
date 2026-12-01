"""Fabriques de données pour les tests."""

from quiz.models import Question


def create_question(**overrides) -> Question:
    data = {
        "text": "Question de test ?",
        "choice_a": "Réponse A",
        "choice_b": "Réponse B",
        "choice_c": "Réponse C",
        "choice_d": "Réponse D",
        "correct": "a",
        "theme": "Test",
        "difficulty": Question.Difficulty.EASY,
        "explanation": "Parce que.",
    }
    data.update(overrides)
    return Question.objects.create(**data)
