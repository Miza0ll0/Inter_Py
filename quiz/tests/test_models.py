from django.core.exceptions import ValidationError
from django.test import TestCase

from .factories import create_question


class QuestionModelTests(TestCase):
    def test_choices_ignore_empty_optional_answers(self):
        question = create_question(choice_c="", choice_d="")

        self.assertEqual(
            question.choices(),
            [("a", "Réponse A"), ("b", "Réponse B")],
        )

    def test_choices_include_all_filled_answers(self):
        question = create_question()

        self.assertEqual(len(question.choices()), 4)

    def test_correct_label(self):
        question = create_question(correct="c")

        self.assertEqual(question.correct_label(), "Réponse C")

    def test_is_correct(self):
        question = create_question(correct="b")

        self.assertTrue(question.is_correct("b"))
        self.assertFalse(question.is_correct("a"))
        self.assertFalse(question.is_correct(None))

    def test_clean_rejects_answer_pointing_to_empty_choice(self):
        question = create_question(choice_d="", correct="d")

        with self.assertRaises(ValidationError):
            question.full_clean()

    def test_str_is_truncated(self):
        question = create_question(text="x" * 120)

        self.assertLessEqual(len(str(question)), 51)
