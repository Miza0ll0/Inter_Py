import sqlite3
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase

from quiz.models import Question
from quiz.seed_data import QUESTIONS

from .factories import create_question


class SeedQuestionsCommandTests(TestCase):
    def call_seed(self, *args):
        call_command("seed_questions", *args, stdout=StringIO())

    def test_seed_creates_all_questions(self):
        self.call_seed()

        self.assertEqual(Question.objects.count(), len(QUESTIONS))

    def test_seed_is_idempotent(self):
        self.call_seed()
        self.call_seed()

        self.assertEqual(Question.objects.count(), len(QUESTIONS))

    def test_update_refreshes_existing_questions(self):
        payload = QUESTIONS[0]
        question = create_question(text=payload["text"], theme="Ancien thème")

        self.call_seed("--update")

        question.refresh_from_db()
        self.assertEqual(question.theme, payload["theme"])

    def test_flush_removes_custom_questions(self):
        create_question(text="Question personnalisée ?")

        self.call_seed("--flush")

        self.assertEqual(Question.objects.count(), len(QUESTIONS))
        self.assertFalse(Question.objects.filter(text="Question personnalisée ?").exists())


class SyncQuestionsCommandTests(TestCase):
    def make_source(self, directory: str) -> Path:
        source = Path(directory) / "db.sqlite3"
        connection = sqlite3.connect(source)
        try:
            with connection:
                connection.execute(
                    """
                    CREATE TABLE quiz_question (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        text TEXT NOT NULL,
                        choice_a TEXT NOT NULL,
                        choice_b TEXT NOT NULL,
                        choice_c TEXT NOT NULL DEFAULT '',
                        choice_d TEXT NOT NULL DEFAULT '',
                        correct TEXT NOT NULL,
                        theme TEXT NOT NULL DEFAULT '',
                        difficulty TEXT NOT NULL DEFAULT 'medium',
                        explanation TEXT NOT NULL DEFAULT '',
                        is_active INTEGER NOT NULL DEFAULT 1,
                        source TEXT NOT NULL DEFAULT 'manual'
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO quiz_question (
                        text, choice_a, choice_b, choice_c, choice_d, correct,
                        theme, difficulty, explanation, is_active, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "Question locale ?",
                        "Oui",
                        "Non",
                        "",
                        "",
                        "a",
                        "Réseaux",
                        "hard",
                        "Parce que le réseau.",
                        1,
                        "ai",
                    ),
                )
        finally:
            connection.close()
        return source

    def test_copies_questions_and_themes_from_sqlite(self):
        with TemporaryDirectory() as directory:
            source = self.make_source(directory)
            call_command(
                "sync_questions_from_sqlite",
                "--source",
                str(source),
                stdout=StringIO(),
            )

        question = Question.objects.get(text="Question locale ?")
        self.assertEqual(question.theme, "Réseaux")
        self.assertEqual(question.difficulty, Question.Difficulty.HARD)
        self.assertEqual(question.source, Question.Source.AI)
        self.assertTrue(question.is_active)

    def test_dry_run_does_not_write(self):
        with TemporaryDirectory() as directory:
            source = self.make_source(directory)
            call_command(
                "sync_questions_from_sqlite",
                "--source",
                str(source),
                "--dry-run",
                stdout=StringIO(),
            )

        self.assertFalse(Question.objects.filter(text="Question locale ?").exists())
