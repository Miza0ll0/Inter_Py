"""Analyse des fichiers de questions déposés dans la zone administrateur.

Les fichiers CSV et JSON sont convertis en dictionnaires directement
utilisables par ``Question.objects.create``. Rien n'est écrit en base ici :
cette fonction ne fait que valider et normaliser les données.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from .models import Question

MAX_UPLOAD_BYTES = 1_000_000
MAX_ROWS = 200

FIELD_LIMITS = {
    "text": 500,
    "choice_a": 255,
    "choice_b": 255,
    "choice_c": 255,
    "choice_d": 255,
    "explanation": 1000,
    "theme": 100,
}


class QuizUploadError(Exception):
    """Erreur de lecture ou de validation d'un fichier de questions."""


def decode_upload(uploaded) -> str:
    """Lit un fichier téléversé avec une limite de taille et un encodage sûr."""
    if getattr(uploaded, "size", 0) > MAX_UPLOAD_BYTES:
        raise QuizUploadError(
            f"Le fichier est trop volumineux (maximum {MAX_UPLOAD_BYTES // 1000} Ko)."
        )
    raw = uploaded.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise QuizUploadError(
            f"Le fichier est trop volumineux (maximum {MAX_UPLOAD_BYTES // 1000} Ko)."
        )
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise QuizUploadError("Le fichier doit être encodé en UTF-8.") from exc
    if not text.strip():
        raise QuizUploadError("Le fichier est vide.")
    return text


def parse_upload(text: str, filename: str = "") -> list[dict[str, Any]]:
    """Détecte le format puis renvoie des questions normalisées."""
    name = (filename or "").lower()
    stripped = text.lstrip()
    if name.endswith(".json") or stripped.startswith(("[", "{")):
        questions = _parse_json(text)
    elif name.endswith(".csv") or "," in stripped.splitlines()[0] or ";" in stripped.splitlines()[0]:
        questions = _parse_csv(text)
    else:
        raise QuizUploadError("Format non reconnu : utilisez un fichier .csv ou .json.")
    if not questions:
        raise QuizUploadError("Aucune question valide n'a été trouvée dans le fichier.")
    return questions


def _parse_json(text: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise QuizUploadError("Le fichier JSON est invalide.") from exc
    if isinstance(data, dict):
        data = data.get("questions", [])
    if not isinstance(data, list):
        raise QuizUploadError("Le JSON doit contenir une liste de questions.")
    if len(data) > MAX_ROWS:
        raise QuizUploadError(f"Le fichier ne peut pas dépasser {MAX_ROWS} questions.")
    return [_normalize(item, index) for index, item in enumerate(data, start=1)]


def _parse_csv(text: str) -> list[dict[str, Any]]:
    header = text.splitlines()[0] if text.splitlines() else ""
    delimiter = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames or "text" not in reader.fieldnames:
        raise QuizUploadError(
            "Le CSV doit contenir une en-tête avec au moins la colonne « text »."
        )
    rows = list(reader)
    if len(rows) > MAX_ROWS:
        raise QuizUploadError(f"Le fichier ne peut pas dépasser {MAX_ROWS} questions.")
    return [_normalize(row, index) for index, row in enumerate(rows, start=2)]


def _normalize(item: Any, index: int) -> dict[str, Any]:
    """Vérifie une ligne et la convertit en valeurs de modèle."""
    if not isinstance(item, dict):
        raise QuizUploadError(f"Ligne {index} : la question doit être un objet.")

    payload: dict[str, Any] = {}
    for field, limit in FIELD_LIMITS.items():
        value = str(item.get(field, "") or "").strip()
        payload[field] = value[:limit].rstrip()

    if not payload["text"] or not payload["choice_a"] or not payload["choice_b"]:
        raise QuizUploadError(
            f"Ligne {index} : l'énoncé et les propositions A et B sont obligatoires."
        )

    correct = str(item.get("correct", "") or "").strip().lower()
    if correct not in {"a", "b", "c", "d"} or not payload[f"choice_{correct}"]:
        raise QuizUploadError(f"Ligne {index} : la bonne réponse doit être A, B, C ou D.")

    difficulty = str(item.get("difficulty", "") or "").strip().lower()
    if difficulty not in dict(Question.Difficulty.choices):
        difficulty = Question.Difficulty.MEDIUM

    payload["correct"] = correct
    payload["difficulty"] = difficulty
    payload["theme"] = payload["theme"] or "Import"
    payload["is_active"] = True
    payload["source"] = Question.Source.IMPORT
    return payload
