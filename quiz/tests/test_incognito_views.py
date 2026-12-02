from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from quiz.constants import INCOGNITO_LAST_UPLOAD_KEY
from quiz.models import Question

from .factories import create_question
from .test_imports import CSV, JSON


class IncognitoAccessTests(TestCase):
    def setUp(self):
        self.url = reverse("quiz:incognito_home")

    def test_anonymous_user_is_redirected_to_admin_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_non_staff_user_is_rejected(self):
        get_user_model().objects.create_user(username="joueur", password="pass12345")
        self.client.login(username="joueur", password="pass12345")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_staff_user_can_open_hidden_page(self):
        staff = get_user_model().objects.create_user(
            username="admin", password="pass12345", is_staff=True
        )
        self.client.force_login(staff)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Zone incognito")
        self.assertContains(response, "Ajouter une question")

    def test_hidden_link_is_not_shown_to_non_staff_users(self):
        user = get_user_model().objects.create_user(
            username="joueur", password="pass12345"
        )
        self.client.force_login(user)

        response = self.client.get(reverse("quiz:index"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Zone incognito")


class IncognitoQuestionTests(TestCase):
    def setUp(self):
        staff = get_user_model().objects.create_user(
            username="admin", password="pass12345", is_staff=True
        )
        self.client.force_login(staff)

    def test_manual_add_creates_imported_question(self):
        response = self.client.post(
            reverse("quiz:incognito_add"),
            {
                "text": "Quelle est la capitale de la France ?",
                "choice_a": "Paris",
                "choice_b": "Lyon",
                "choice_c": "Nice",
                "choice_d": "Marseille",
                "correct": "a",
                "theme": "Géographie",
                "difficulty": "easy",
                "is_active": "on",
            },
            follow=True,
        )

        self.assertContains(response, "Question ajoutée à la base.")
        question = Question.objects.get()
        self.assertEqual(question.source, Question.Source.IMPORT)
        self.assertEqual(question.theme, "Géographie")

    def test_invalid_manual_add_does_not_create_question(self):
        response = self.client.post(
            reverse("quiz:incognito_add"),
            {"text": "Incomplète", "choice_a": "A", "choice_b": "B", "correct": "z"},
            follow=True,
        )

        self.assertContains(response, "Vérifiez les champs")
        self.assertEqual(Question.objects.count(), 0)

    def test_csv_upload_creates_questions_and_remembers_batch(self):
        uploaded = SimpleUploadedFile("questions.csv", CSV.encode("utf-8"), "text/csv")

        response = self.client.post(
            reverse("quiz:incognito_upload"), {"file": uploaded}, follow=True
        )

        self.assertContains(response, "2 question(s) importée(s)")
        self.assertEqual(Question.objects.filter(source=Question.Source.IMPORT).count(), 2)
        batch = self.client.session[INCOGNITO_LAST_UPLOAD_KEY]
        self.assertEqual(batch["count"], 2)
        self.assertEqual(batch["filename"], "questions.csv")

    def test_json_upload_creates_questions(self):
        uploaded = SimpleUploadedFile("questions.json", JSON.encode("utf-8"), "application/json")

        response = self.client.post(
            reverse("quiz:incognito_upload"), {"file": uploaded}, follow=True
        )

        self.assertContains(response, "1 question(s) importée(s)")
        self.assertEqual(Question.objects.count(), 1)

    def test_bad_upload_is_reported(self):
        uploaded = SimpleUploadedFile("questions.txt", b"texte libre", "text/plain")

        response = self.client.post(
            reverse("quiz:incognito_upload"), {"file": uploaded}, follow=True
        )

        self.assertContains(response, "Format non reconnu")
        self.assertEqual(Question.objects.count(), 0)

    def test_delete_selected_only_removes_imported_questions(self):
        imported = create_question(source=Question.Source.IMPORT)
        manual = create_question(source=Question.Source.MANUAL)

        response = self.client.post(
            reverse("quiz:incognito_delete"), {"selected": [imported.pk]}, follow=True
        )

        self.assertContains(response, "1 question(s) supprimée(s)")
        self.assertEqual(list(Question.objects.all()), [manual])

    def test_delete_form_rejects_non_imported_question(self):
        manual = create_question(source=Question.Source.MANUAL)
        create_question(source=Question.Source.IMPORT)

        response = self.client.post(
            reverse("quiz:incognito_delete"), {"selected": [manual.pk]}, follow=True
        )

        self.assertContains(response, "Sélectionnez au moins une question")
        self.assertTrue(Question.objects.filter(pk=manual.pk).exists())

    def test_delete_last_upload_removes_only_the_batch(self):
        uploaded = SimpleUploadedFile("questions.csv", CSV.encode("utf-8"), "text/csv")
        self.client.post(reverse("quiz:incognito_upload"), {"file": uploaded})
        manual = create_question(source=Question.Source.MANUAL)

        response = self.client.post(reverse("quiz:incognito_delete_upload"), follow=True)

        self.assertContains(response, "Dernier import effacé")
        self.assertNotIn(INCOGNITO_LAST_UPLOAD_KEY, self.client.session)
        self.assertEqual(list(Question.objects.all()), [manual])
