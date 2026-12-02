"""Copie les questions d'une base SQLite locale vers la base Django active.

Cette commande sert au transfert initial vers PostgreSQL (par exemple Render) :

    $env:DATABASE_URL = "postgresql://..."
    python manage.py sync_questions_from_sqlite --source db.sqlite3

Elle ne copie que les questions (et donc leurs thèmes), pas les comptes ni les
sessions. Les doublons sont repérés par l'énoncé.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from quiz.models import Question

FIELDS = (
    "text",
    "choice_a",
    "choice_b",
    "choice_c",
    "choice_d",
    "correct",
    "theme",
    "difficulty",
    "explanation",
    "is_active",
    "source",
)


class Command(BaseCommand):
    help = "Copie les questions d'une base SQLite locale vers la base configurée."

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default="db.sqlite3",
            help="Chemin de la base SQLite source (défaut : db.sqlite3).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Affiche le nombre de questions sans rien écrire.",
        )

    def handle(self, *args, **options):
        source = Path(options["source"]).expanduser().resolve()
        if not source.is_file():
            raise CommandError(f"Base SQLite introuvable : {source}")

        rows = self._read_rows(source)
        if not rows:
            self.stdout.write(self.style.WARNING("Aucune question à copier."))
            return

        if options["dry_run"]:
            self.stdout.write(
                self.style.WARNING(f"{len(rows)} question(s) seraient copiées (dry-run).")
            )
            return

        created = updated = skipped = 0
        with transaction.atomic():
            for row in rows:
                text = str(row["text"] or "").strip()
                correct = str(row["correct"] or "").strip().lower()
                if not text or correct not in {"a", "b", "c", "d"}:
                    skipped += 1
                    continue

                defaults = {
                    "choice_a": str(row["choice_a"] or "")[:255],
                    "choice_b": str(row["choice_b"] or "")[:255],
                    "choice_c": str(row["choice_c"] or "")[:255],
                    "choice_d": str(row["choice_d"] or "")[:255],
                    "correct": correct,
                    "theme": str(row["theme"] or "")[:100],
                    "difficulty": self._difficulty(row["difficulty"]),
                    "explanation": str(row["explanation"] or ""),
                    "is_active": bool(row["is_active"]),
                    "source": self._source(row["source"]),
                }

                existing = Question.objects.filter(text=text).first()
                if existing is None:
                    Question.objects.create(text=text, **defaults)
                    created += 1
                else:
                    for field, value in defaults.items():
                        setattr(existing, field, value)
                    existing.save()
                    updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"{created} question(s) créée(s), {updated} mise(s) à jour, "
                f"{skipped} ignorée(s)."
            )
        )

    def _read_rows(self, source: Path) -> list[sqlite3.Row]:
        try:
            connection = sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)
            connection.row_factory = sqlite3.Row
            try:
                columns = ", ".join(FIELDS)
                return list(connection.execute(f"SELECT {columns} FROM quiz_question"))
            finally:
                connection.close()
        except sqlite3.Error as exc:
            raise CommandError(
                "Impossible de lire la base SQLite source. "
                "Vérifiez que les migrations y ont été appliquées."
            ) from exc

    @staticmethod
    def _difficulty(value) -> str:
        difficulty = str(value or "").strip().lower()
        if difficulty in dict(Question.Difficulty.choices):
            return difficulty
        return Question.Difficulty.MEDIUM

    @staticmethod
    def _source(value) -> str:
        source = str(value or "").strip().lower()
        if source in dict(Question.Source.choices):
            return source
        return Question.Source.MANUAL
