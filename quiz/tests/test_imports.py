from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from quiz.imports import QuizUploadError, decode_upload, parse_upload
from quiz.models import Question

CSV = """text,choice_a,choice_b,choice_c,choice_d,correct,theme,difficulty,explanation
Capitale de la France ?,Paris,Lyon,Nice,Marseille,a,Géographie,easy,Paris est la capitale.
Combien font 2+2 ?,3,4,5,6,b,Maths,easy,Addition simple.
"""

JSON = """[
  {
    "text": "Quelle est la capitale de la France ?",
    "choice_a": "Paris",
    "choice_b": "Lyon",
    "choice_c": "Nice",
    "choice_d": "Marseille",
    "correct": "A",
    "theme": "Géographie",
    "difficulty": "easy"
  }
]"""


class ParseUploadTests(TestCase):
    def test_csv_rows_are_normalised(self):
        questions = parse_upload(CSV, "questions.csv")

        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]["correct"], "a")
        self.assertEqual(questions[0]["theme"], "Géographie")
        self.assertEqual(questions[0]["source"], Question.Source.IMPORT)
        self.assertTrue(questions[0]["is_active"])
        self.assertEqual(questions[1]["explanation"], "Addition simple.")

    def test_semicolon_csv_is_supported(self):
        csv_text = CSV.replace(",", ";")

        questions = parse_upload(csv_text, "questions.csv")

        self.assertEqual(len(questions), 2)
        self.assertEqual(questions[0]["choice_a"], "Paris")

    def test_json_accepts_uppercase_correct_and_default_theme(self):
        questions = parse_upload(JSON, "questions.json")

        self.assertEqual(questions[0]["correct"], "a")
        self.assertEqual(questions[0]["theme"], "Géographie")
        self.assertEqual(questions[0]["difficulty"], "easy")

    def test_json_can_wrap_questions_in_an_object(self):
        questions = parse_upload('{"questions": ' + JSON + "}", "questions.json")

        self.assertEqual(len(questions), 1)

    def test_missing_header_is_rejected(self):
        with self.assertRaises(QuizUploadError) as ctx:
            parse_upload("Bonjour,monde", "questions.csv")

        self.assertIn("en-tête", str(ctx.exception))

    def test_invalid_correct_choice_is_rejected(self):
        csv_text = CSV.replace("Marseille,a,Géographie", "Marseille,z,Géographie")

        with self.assertRaises(QuizUploadError) as ctx:
            parse_upload(csv_text, "questions.csv")

        self.assertIn("Ligne 2", str(ctx.exception))

    def test_unknown_format_is_rejected(self):
        with self.assertRaises(QuizUploadError) as ctx:
            parse_upload("question simple", "questions.txt")

        self.assertIn("Format non reconnu", str(ctx.exception))


class DecodeUploadTests(TestCase):
    def test_utf8_bom_is_removed(self):
        uploaded = SimpleUploadedFile("q.csv", b"\xef\xbb\xbf" + CSV.encode("utf-8"))

        text = decode_upload(uploaded)

        self.assertTrue(text.startswith("text,"))

    def test_too_large_file_is_rejected(self):
        uploaded = SimpleUploadedFile("q.csv", b"x" * 1_100_000)

        with self.assertRaises(QuizUploadError) as ctx:
            decode_upload(uploaded)

        self.assertIn("trop volumineux", str(ctx.exception))
