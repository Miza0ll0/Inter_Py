from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from quiz.constants import AI_CHAT_KEY, AI_DRAFTS_KEY, AI_PLAN_KEY, SOLO_SESSION_KEY
from quiz.models import Question

from .test_ai import SAMPLE_QUESTION


@override_settings(GOOGLE_API_KEY="test-key", AI_RATE_LIMIT_PER_HOUR=100)
class AiHomeTests(TestCase):
    def test_page_reports_active_assistant(self):
        response = self.client.get(reverse("quiz:ai_home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Assistant actif")
        self.assertContains(response, "Générer des questions")

    @override_settings(GOOGLE_API_KEY="")
    def test_page_explains_missing_key(self):
        response = self.client.get(reverse("quiz:ai_home"))

        self.assertContains(response, "Assistant non configuré")
        self.assertContains(response, "GOOGLE_API_KEY")


@override_settings(GOOGLE_API_KEY="test-key", AI_RATE_LIMIT_PER_HOUR=100)
class AiGenerateAndViewTests(TestCase):
    def test_generate_stores_drafts_in_session(self):
        with patch("quiz.ai_views.ai.generate_questions", return_value=[SAMPLE_QUESTION]) as call:
            response = self.client.post(
                reverse("quiz:ai_generate"),
                {"theme": "Géographie", "difficulty": "easy", "count": 1},
            )

        self.assertRedirects(response, reverse("quiz:ai_home"))
        self.assertEqual(len(self.client.session[AI_DRAFTS_KEY]), 1)
        call.assert_called_once_with("Géographie", "easy", 1)

    @override_settings(GOOGLE_API_KEY="")
    def test_generate_is_blocked_without_key(self):
        response = self.client.post(
            reverse("quiz:ai_generate"),
            {"theme": "Géographie", "difficulty": "easy", "count": 1},
            follow=True,
        )

        self.assertContains(response, "Assistant IA non configuré")
        self.assertNotIn(AI_DRAFTS_KEY, self.client.session)

    def test_import_creates_question_with_ai_source(self):
        session = self.client.session
        session[AI_DRAFTS_KEY] = [SAMPLE_QUESTION]
        session.save()

        response = self.client.post(reverse("quiz:ai_import"), {"selected": ["0"]})

        self.assertRedirects(response, reverse("quiz:index"))
        question = Question.objects.get()
        self.assertEqual(question.source, Question.Source.AI)
        self.assertNotIn(AI_DRAFTS_KEY, self.client.session)

    def test_import_can_start_a_solo_round(self):
        session = self.client.session
        session[AI_DRAFTS_KEY] = [SAMPLE_QUESTION]
        session.save()

        response = self.client.post(
            reverse("quiz:ai_import"), {"selected": ["0"], "play_now": "on"}
        )

        self.assertRedirects(response, reverse("quiz:quiz_round"))
        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(len(state["question_ids"]), 1)

    def test_import_requires_a_selection(self):
        session = self.client.session
        session[AI_DRAFTS_KEY] = [SAMPLE_QUESTION]
        session.save()

        response = self.client.post(reverse("quiz:ai_import"), {}, follow=True)

        self.assertContains(response, "Sélectionnez au moins une question")
        self.assertEqual(Question.objects.count(), 0)


@override_settings(GOOGLE_API_KEY="test-key", AI_RATE_LIMIT_PER_HOUR=100)
class AiTutorViewTests(TestCase):
    def setUp(self):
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
        self.client.post(reverse("quiz:start_round"), {"theme": ""})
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
        self.client.post(reverse("quiz:start_round"), {"theme": ""})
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
        self.assertNotIn("hint", self.client.session[SOLO_SESSION_KEY])

    def test_explanation_is_added_after_answer(self):
        self.client.post(reverse("quiz:start_round"), {"theme": ""})
        self.client.post(reverse("quiz:quiz_round"), {"choice": "a"})
        with patch("quiz.ai_views.ai.explain_answer", return_value="Parce que Paris."):
            response = self.client.post(
                reverse("quiz:ai_explain"),
                {"question_id": self.question.pk},
                follow=True,
            )

        self.assertContains(response, "Explication de l'IA")
        feedback = self.client.session[SOLO_SESSION_KEY]["feedback"]
        self.assertEqual(feedback["ai_explanation"], "Parce que Paris.")

    @override_settings(AI_RATE_LIMIT_PER_HOUR=0)
    def test_rate_limit_blocks_request(self):
        with patch("quiz.ai_views.ai.chat_answer") as call:
            response = self.client.post(
                reverse("quiz:ai_chat"), {"message": "Bonjour"}, follow=True
            )

        self.assertContains(response, "Limite de 0 demandes IA par heure atteinte")
        call.assert_not_called()
