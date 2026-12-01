from django.test import TestCase

from quiz.constants import TIMER_CHOICES, TIMER_DEFAULT
from quiz.forms import (
    AiGenerateForm,
    DeleteQuestionsForm,
    QuestionForm,
    StartDuelForm,
    StartRoundForm,
    UploadQuestionsForm,
)

from .factories import create_question


class StartRoundFormTests(TestCase):
    def test_theme_choices_include_empty_option(self):
        form = StartRoundForm(themes=["Histoire", "Science"])

        self.assertEqual(
            list(form.fields["theme"].choices),
            [
                ("", "Tous les thèmes"),
                ("Histoire", "Histoire"),
                ("Science", "Science"),
            ],
        )

    def test_unknown_theme_is_rejected(self):
        form = StartRoundForm(
            {"theme": "Inconnu", "timer": TIMER_DEFAULT}, themes=["Histoire"]
        )

        self.assertFalse(form.is_valid())

    def test_timer_offers_10_30_and_none(self):
        form = StartRoundForm(themes=[])

        self.assertEqual(list(form.fields["timer"].choices), TIMER_CHOICES)
        self.assertEqual(form.fields["timer"].initial, TIMER_DEFAULT)

    def test_unknown_timer_is_rejected(self):
        form = StartRoundForm({"theme": "", "timer": "999"}, themes=[])

        self.assertFalse(form.is_valid())
        self.assertIn("timer", form.errors)

    def test_none_timer_is_accepted(self):
        form = StartRoundForm({"theme": "", "timer": "none"}, themes=[])

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["timer"], "none")


class StartDuelFormTests(TestCase):
    def test_empty_names_fall_back_to_defaults(self):
        form = StartDuelForm(
            {"player1": "  ", "player2": "", "theme": "", "timer": TIMER_DEFAULT},
            themes=[],
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["player1"], "Joueur 1")
        self.assertEqual(form.cleaned_data["player2"], "Joueur 2")

    def test_names_are_stripped(self):
        form = StartDuelForm(
            {
                "player1": "  Alice  ",
                "player2": "Bob",
                "theme": "",
                "timer": TIMER_DEFAULT,
            },
            themes=[],
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["player1"], "Alice")

    def test_identical_names_are_rejected(self):
        form = StartDuelForm(
            {
                "player1": "Alex",
                "player2": " alex ",
                "theme": "",
                "timer": TIMER_DEFAULT,
            },
            themes=[],
        )

        self.assertFalse(form.is_valid())
        self.assertIn("noms différents", str(form.errors))


class AdminFormsTests(TestCase):
    def test_question_form_rejects_missing_correct_choice(self):
        form = QuestionForm(
            {
                "text": "Question ?",
                "choice_a": "A",
                "choice_b": "B",
                "correct": "c",
                "theme": "Test",
                "difficulty": "easy",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("correspondre", str(form.errors))

    def test_question_form_accepts_valid_question(self):
        form = QuestionForm(
            {
                "text": "Question ?",
                "choice_a": "A",
                "choice_b": "B",
                "choice_c": "C",
                "correct": "c",
                "theme": "Test",
                "difficulty": "easy",
                "is_active": "on",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_upload_form_requires_a_file(self):
        self.assertFalse(UploadQuestionsForm({}).is_valid())

    def test_delete_form_builds_choices_from_questions(self):
        question = create_question(theme="Science")

        form = DeleteQuestionsForm(questions=[question])
        choices = list(form.fields["selected"].choices)

        self.assertEqual(len(choices), 1)
        self.assertEqual(choices[0][0], str(question.pk))
        self.assertIn("Science", choices[0][1])


class AiGenerateFormTests(TestCase):
    def test_play_now_is_optional(self):
        form = AiGenerateForm(
            {"theme": "Histoire", "difficulty": "easy", "count": 3}
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertFalse(form.cleaned_data["play_now"])
