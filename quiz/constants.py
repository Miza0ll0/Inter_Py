"""Constantes partagées par l'application quiz."""

ROUND_SIZE = 10
TIMER_SECONDS = 15
TIMER_DEFAULT = "15"

# Valeurs possibles du chronomètre. ``none`` désactive le minuteur.
TIMER_CHOICES = [
    ("10", "10 secondes"),
    ("15", "15 secondes"),
    ("30", "30 secondes"),
    ("none", "Sans chrono"),
]
TIMER_VALUES = {"10": 10, "15": 15, "30": 30, "none": None}

SOLO_SESSION_KEY = "solo_round"
DUEL_SESSION_KEY = "duel_round"
TIMER_PREFERENCE_KEY = "timer_choice"
INCOGNITO_LAST_UPLOAD_KEY = "incognito_last_upload"

# Données de l'assistant IA stockées en session (côté serveur).
AI_LAST_BATCH_KEY = "ai_last_batch"
AI_CHAT_KEY = "ai_chat"
AI_PLAN_KEY = "ai_study_plan"
AI_CALLS_KEY = "ai_calls"
AI_COURSE_KEY = "ai_course_document"


def timer_seconds(choice: str | None) -> int | None:
    """Convertit le choix du formulaire en secondes (``None`` = sans chrono)."""
    return TIMER_VALUES.get(str(choice or TIMER_DEFAULT), TIMER_SECONDS)
