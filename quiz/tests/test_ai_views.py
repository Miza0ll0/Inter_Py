from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from quiz.constants import (
    AI_CHAT_KEY,
    AI_COURSE_KEY,
    AI_LAST_BATCH_KEY,
    AI_PLAN_KEY,
    SOLO_SESSION_KEY,
    TIMER_PREFERENCE_KEY,
)
from quiz.models import Question

from .test_ai import SAMPLE_QUESTION


class LoggedInTestCase(TestCase):
    """Base des tests IA : l'assistant exige désormais un compte connecté."""

    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user(
            username="joueur", password="pass12345"
        )
        self.client.force_login(self.user)


class AiAccessTests(TestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("quiz:ai_home"))

        self.assertRedirects(
            response, f"{reverse('quiz:login')}?next={reverse('quiz:ai_home')}"
        )

    def test_anonymous_user_cannot_generate_questions(self):
        response = self.client.post(
            reverse("quiz:ai_generate"),
            {"theme": "Géographie", "difficulty": "easy", "count": 1},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("quiz:login"), response.url)
        self.assertEqual(Question.objects.count(), 0)


@override_settings(GOOGLE_API_KEY="test-key", AI_RATE_LIMIT_PER_HOUR=100)
class AiHomeTests(LoggedInTestCase):
    def test_page_reports_active_assistant(self):
        response = self.client.get(reverse("quiz:ai_home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Assistant actif")
        self.assertContains(response, "Générer des questions")
        self.assertContains(response, "Importer un fichier de cours")
        self.assertContains(response, "enregistrées")
        self.assertNotContains(response, "Importer la sélection")

    @override_settings(GOOGLE_API_KEY="")
    def test_page_explains_missing_key(self):
        response = self.client.get(reverse("quiz:ai_home"))

        self.assertContains(response, "Assistant non configuré")
        self.assertContains(response, "GOOGLE_API_KEY")


@override_settings(GOOGLE_API_KEY="test-key", AI_RATE_LIMIT_PER_HOUR=100)
class AiGenerateAndViewTests(LoggedInTestCase):
    def test_generate_saves_questions_directly_in_database(self):
        payload = {**SAMPLE_QUESTION, "theme": "Géographie"}
        with patch("quiz.ai_views.ai.generate_questions", return_value=[payload]) as call:
            response = self.client.post(
                reverse("quiz:ai_generate"),
                {"theme": "Géographie", "difficulty": "easy", "count": 1},
            )

        self.assertRedirects(response, reverse("quiz:ai_home"))
        call.assert_called_once_with("Géographie", "easy", 1)
        question = Question.objects.get()
        self.assertEqual(question.source, Question.Source.AI)
        self.assertEqual(question.text, SAMPLE_QUESTION["text"])
        self.assertEqual(question.theme, "Géographie")
        self.assertEqual(question.created_by, self.user)
        batch = self.client.session[AI_LAST_BATCH_KEY]
        self.assertEqual(batch["count"], 1)
        self.assertEqual(batch["ids"], [question.pk])
        self.assertEqual(batch["theme"], "Géographie")

    def test_generate_can_start_a_solo_round_with_the_saved_timer(self):
        session = self.client.session
        session[TIMER_PREFERENCE_KEY] = "10"
        session.save()

        with patch("quiz.ai_views.ai.generate_questions", return_value=[SAMPLE_QUESTION]):
            response = self.client.post(
                reverse("quiz:ai_generate"),
                {
                    "theme": "Géographie",
                    "difficulty": "easy",
                    "count": 1,
                    "play_now": "on",
                },
            )

        self.assertRedirects(response, reverse("quiz:quiz_round"))
        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["question_ids"], [Question.objects.get().pk])
        self.assertEqual(state["timer_seconds"], 10)

    def test_course_upload_is_extracted_and_stored_in_session(self):
        upload = SimpleUploadedFile(
            "cours.txt",
            "La photosynthèse transforme la lumière en énergie chimique.".encode(),
        )

        response = self.client.post(
            reverse("quiz:ai_course_upload"), {"file": upload}, follow=True
        )

        self.assertContains(response, "Cours « cours.txt » analysé")
        document = self.client.session[AI_COURSE_KEY]
        self.assertEqual(document["name"], "cours.txt")
        self.assertIn("photosynthèse", document["text"])

    def test_course_upload_rejects_unknown_format(self):
        upload = SimpleUploadedFile("cours.exe", b"binaire" * 10)

        response = self.client.post(
            reverse("quiz:ai_course_upload"), {"file": upload}, follow=True
        )

        self.assertContains(response, "Format non reconnu")
        self.assertNotIn(AI_COURSE_KEY, self.client.session)

    def test_clear_course_removes_document(self):
        session = self.client.session
        session[AI_COURSE_KEY] = {"name": "cours.txt", "text": "Contenu du cours."}
        session.save()

        response = self.client.post(reverse("quiz:ai_course_clear"), follow=True)

        self.assertContains(response, "Fichier de cours retiré")
        self.assertNotIn(AI_COURSE_KEY, self.client.session)

    def test_generate_uses_uploaded_course_when_theme_is_empty(self):
        course_text = "La mitochondrie produit l'énergie de la cellule."
        session = self.client.session
        session[AI_COURSE_KEY] = {
            "name": "cours.txt",
            "text": course_text,
            "characters": len(course_text),
            "truncated": False,
        }
        session.save()

        with patch("quiz.ai_views.ai.generate_questions", return_value=[SAMPLE_QUESTION]) as call:
            self.client.post(
                reverse("quiz:ai_generate"),
                {"theme": "", "difficulty": "easy", "count": 1},
            )

        call.assert_called_once_with(
            "Cours : cours.txt", "easy", 1, course_text=course_text
        )
        self.assertEqual(
            self.client.session[AI_LAST_BATCH_KEY]["theme"], "Cours : cours.txt"
        )

    @override_settings(GOOGLE_API_KEY="")
    def test_generate_is_blocked_without_key(self):
        response = self.client.post(
            reverse("quiz:ai_generate"),
            {"theme": "Géographie", "difficulty": "easy", "count": 1},
            follow=True,
        )

        self.assertContains(response, "Assistant IA non configuré")
        self.assertEqual(Question.objects.count(), 0)
        self.assertNotIn(AI_LAST_BATCH_KEY, self.client.session)

    def test_invalid_form_does_not_call_gemini(self):
        with patch("quiz.ai_views.ai.generate_questions") as call:
            response = self.client.post(
                reverse("quiz:ai_generate"),
                {"theme": "Géographie", "difficulty": "easy", "count": 0},
                follow=True,
            )

        self.assertContains(response, "Vérifiez le thème")
        call.assert_not_called()

    def test_delete_batch_removes_only_generated_questions(self):
        with patch("quiz.ai_views.ai.generate_questions", return_value=[SAMPLE_QUESTION]):
            self.client.post(
                reverse("quiz:ai_generate"),
                {"theme": "Géographie", "difficulty": "easy", "count": 1},
            )
        manual = Question.objects.create(
            text="Question manuelle ?",
            choice_a="A",
            choice_b="B",
            correct="a",
        )

        response = self.client.post(reverse("quiz:ai_delete_batch"), follow=True)

        self.assertContains(response, "1 question(s) générée(s) supprimée(s)")
        self.assertNotIn(AI_LAST_BATCH_KEY, self.client.session)
        self.assertEqual(list(Question.objects.all()), [manual])

    def test_delete_batch_without_batch_is_harmless(self):
        response = self.client.post(reverse("quiz:ai_delete_batch"), follow=True)

        self.assertContains(response, "Aucune question générée récemment")


@override_settings(GOOGLE_API_KEY="test-key", AI_RATE_LIMIT_PER_HOUR=100)
class AiTutorViewTests(LoggedInTestCase):
    def setUp(self):
        super().setUp()
        self.question = Question.objects.create(
            text="Capitale de la France ?",
            choice_a="Paris",
            choice_b="Lyon",
            correct="a",
        )

    def test_chat_stores_history_and_displays_answer(self):
        with patch("quiz.ai_views.ai.chat_answer", return_value="Réponse pédagogique."):
            response = self.client.post(
                reverse("quiz:ai_chat"), {"message": "Explique-moi"}, follow=True
            )

        self.assertContains(response, "Réponse pédagogique.")
        history = self.client.session[AI_CHAT_KEY]
        self.assertEqual(history[0], {"role": "user", "text": "Explique-moi"})
        self.assertEqual(history[1]["role"], "assistant")

    def test_clear_chat_removes_history(self):
        session = self.client.session
        session[AI_CHAT_KEY] = [{"role": "user", "text": "Bonjour"}]
        session.save()

        self.client.post(reverse("quiz:ai_clear_chat"))

        self.assertNotIn(AI_CHAT_KEY, self.client.session)

    def test_study_plan_is_displayed(self):
        with patch("quiz.ai_views.ai.study_plan", return_value="1. Lire\n2. Réviser"):
            response = self.client.post(
                reverse("quiz:ai_study_plan"),
                {"theme": "Histoire", "minutes": 30},
                follow=True,
            )

        self.assertContains(response, "Votre plan de révision")
        self.assertContains(response, "2. Réviser")
        self.assertIn(AI_PLAN_KEY, self.client.session)

    def test_hint_is_attached_to_current_question(self):
        self.client.post(reverse("quiz:start_round"), {"theme": "", "timer": "15"})
        with patch("quiz.ai_views.ai.hint", return_value="Pense à la géographie."):
            response = self.client.post(
                reverse("quiz:ai_hint"),
                {"question_id": self.question.pk},
                follow=True,
            )

        self.assertContains(response, "Indice de l'IA")
        self.assertEqual(
            self.client.session[SOLO_SESSION_KEY]["hint"], "Pense à la géographie."
        )

    def test_hint_rejects_foreign_question(self):
        self.client.post(reverse("quiz:start_round"), {"theme": "", "timer": "15"})
        other = Question.objects.create(
            text="Autre question ?",
            choice_a="A",
            choice_b="B",
            correct="a",
        )

        response = self.client.post(
            reverse("quiz:ai_hint"), {"question_id": other.pk}, follow=True
        )

        self.assertContains(response, "appartient pas")
        self.assertIsNone(self.client.session[SOLO_SESSION_KEY].get("hint"))

    def test_correct_answer_gets_a_classic_explanation(self):
        self.client.post(reverse("quiz:start_round"), {"theme": "", "timer": "15"})
        self.client.post(reverse("quiz:quiz_round"), {"choice": "a"})
        with patch("quiz.ai_views.ai.explain_answer", return_value="Parce que Paris.") as call:
            response = self.client.post(
                reverse("quiz:ai_explain"),
                {"question_id": self.question.pk, "mode": "explain"},
                follow=True,
            )

        self.assertContains(response, "Explication de l'IA")
        call.assert_called_once()
        feedback = self.client.session[SOLO_SESSION_KEY]["feedback"]
        self.assertEqual(feedback["ai_mode"], "explain")

    def test_wrong_answer_triggers_deep_dive_on_database_question(self):
        self.client.post(reverse("quiz:start_round"), {"theme": "", "timer": "15"})
        self.client.post(reverse("quiz:quiz_round"), {"choice": "b"})
        with patch("quiz.ai_views.ai.deep_dive", return_value="Recherche approfondie.") as call:
            response = self.client.post(
                reverse("quiz:ai_explain"),
                {"question_id": self.question.pk, "mode": "deep"},
                follow=True,
            )

        self.assertContains(response, "Approfondissement de l'IA")
        self.assertContains(response, "Recherche approfondie.")
        call.assert_called_once_with(self.question, "b", False)
        feedback = self.client.session[SOLO_SESSION_KEY]["feedback"]
        self.assertEqual(feedback["ai_mode"], "deep")

    def test_imported_question_can_be_deep_dived(self):
        imported = Question.objects.create(
            text="Question importée ?",
            choice_a="A",
            choice_b="B",
            correct="a",
            source=Question.Source.IMPORT,
        )
        session = self.client.session
        session[SOLO_SESSION_KEY] = {
            "question_ids": [imported.pk],
            "index": 0,
            "score": 0,
            "answers": [],
            "feedback": {"is_correct": False},
            "timer_choice": "15",
            "timer_seconds": 15,
        }
        session.save()

        with patch("quiz.ai_views.ai.deep_dive", return_value="Approche importée.") as call:
            self.client.post(
                reverse("quiz:ai_explain"), {"question_id": imported.pk, "mode": "deep"}
            )

        call.assert_called_once_with(imported, None, False)

    @override_settings(AI_RATE_LIMIT_PER_HOUR=0)
    def test_rate_limit_blocks_request(self):
        with patch("quiz.ai_views.ai.chat_answer") as call:
            response = self.client.post(
                reverse("quiz:ai_chat"), {"message": "Bonjour"}, follow=True
            )

        self.assertContains(response, "Limite de 0 demandes IA par heure atteinte")
        call.assert_not_called()
