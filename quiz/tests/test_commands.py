from io import StringIO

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
