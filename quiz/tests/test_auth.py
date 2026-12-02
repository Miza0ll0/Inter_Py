from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from quiz.constants import AI_LAST_BATCH_KEY
from quiz.models import Question

from .factories import create_question

PASSWORD = "MotDePasse!2026"


class SignUpTests(TestCase):
    def test_signup_page_is_available(self):
        response = self.client.get(reverse("quiz:signup"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Créer un compte")

    def test_signup_creates_and_logs_in_the_user(self):
        response = self.client.post(
            reverse("quiz:signup"),
            {
                "username": "nouveau",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
            follow=True,
        )

        self.assertRedirects(response, reverse("quiz:ai_home"))
        user = get_user_model().objects.get(username="nouveau")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertContains(response, "Votre historique IA est maintenant personnel")

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("quiz:signup"),
            {
                "username": "nouveau",
                "password1": PASSWORD,
                "password2": "AutreMotDePasse!2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            get_user_model().objects.filter(username="nouveau").exists()
        )

    def test_authenticated_user_is_redirected_away_from_signup(self):
        user = get_user_model().objects.create_user(
            username="deja", password=PASSWORD
        )
        self.client.force_login(user)

        response = self.client.get(reverse("quiz:signup"))

        self.assertRedirects(response, reverse("quiz:ai_home"))


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="joueur", password=PASSWORD
        )

    def test_login_page_is_available(self):
        response = self.client.get(reverse("quiz:login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Se connecter")

    def test_valid_credentials_log_the_user_in(self):
        response = self.client.post(
            reverse("quiz:login"),
            {"username": "joueur", "password": PASSWORD},
        )

        self.assertRedirects(response, reverse("quiz:ai_home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_invalid_credentials_are_rejected(self):
        response = self.client.post(
            reverse("quiz:login"),
            {"username": "joueur", "password": "mauvais-mot-de-passe"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post_and_disconnects(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("quiz:logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("quiz:logout"))

        self.assertRedirects(
            response, reverse("quiz:index"), fetch_redirect_response=False
        )
        self.assertNotIn("_auth_user_id", self.client.session)


class AiHistoryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="owner", password=PASSWORD)
        self.other = User.objects.create_user(username="other", password=PASSWORD)
        self.staff = User.objects.create_user(
            username="staff", password=PASSWORD, is_staff=True
        )
        self.owner_question = create_question(
            text="Question de owner ?",
            theme="Réseaux",
            source=Question.Source.AI,
            created_by=self.owner,
        )
        self.other_question = create_question(
            text="Question de other ?",
            theme="Sécurité",
            source=Question.Source.AI,
            created_by=self.other,
        )

    def test_history_requires_login(self):
        response = self.client.get(reverse("quiz:ai_history"))

        self.assertRedirects(
            response, f"{reverse('quiz:login')}?next={reverse('quiz:ai_history')}"
        )

    def test_user_only_sees_own_questions_and_themes(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse("quiz:ai_history"))

        self.assertContains(response, "Question de owner ?")
        self.assertContains(response, "Réseaux")
        self.assertNotContains(response, "Question de other ?")
        self.assertNotContains(response, "Sécurité")

    def test_staff_sees_the_global_history(self):
        self.client.force_login(self.staff)

        response = self.client.get(reverse("quiz:ai_history"))

        self.assertContains(response, "Historique IA global")
        self.assertContains(response, "Question de owner ?")
        self.assertContains(response, "Question de other ?")

    def test_user_cannot_delete_another_users_batch(self):
        self.client.force_login(self.other)
        session = self.client.session
        session[AI_LAST_BATCH_KEY] = {"ids": [self.owner_question.pk], "count": 1}
        session.save()

        response = self.client.post(reverse("quiz:ai_delete_batch"), follow=True)

        self.assertContains(response, "Aucune question générée récemment")
        self.assertTrue(
            Question.objects.filter(pk=self.owner_question.pk).exists()
        )

    def test_staff_can_delete_any_batch(self):
        self.client.force_login(self.staff)
        session = self.client.session
        session[AI_LAST_BATCH_KEY] = {"ids": [self.owner_question.pk], "count": 1}
        session.save()

        response = self.client.post(reverse("quiz:ai_delete_batch"), follow=True)

        self.assertContains(response, "1 question(s) générée(s) supprimée(s)")
        self.assertFalse(
            Question.objects.filter(pk=self.owner_question.pk).exists()
        )
