from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from quiz.constants import (
    DUEL_SESSION_KEY,
    SOLO_SESSION_KEY,
    TIMER_DEFAULT,
    TIMER_PREFERENCE_KEY,
)
from quiz.models import Question

from .factories import create_question


class LoginRequiredTestMixin:
    """Connecte un joueur : l'accueil et les parties exigent un compte."""

    def setUp(self):
        super().setUp()
        self.user = get_user_model().objects.create_user(
            username="joueur", password="pass12345"
        )
        self.client.force_login(self.user)


class AnonymousAccessTests(TestCase):
    def test_index_redirects_anonymous_to_login(self):
        response = self.client.get(reverse("quiz:index"))

        self.assertRedirects(
            response, f"{reverse('quiz:login')}?next={reverse('quiz:index')}"
        )

    def test_start_round_redirects_anonymous_to_login(self):
        response = self.client.post(
            reverse("quiz:start_round"), {"theme": "", "timer": TIMER_DEFAULT}
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("quiz:login"), response.url)

    def test_round_redirects_anonymous_to_login(self):
        response = self.client.get(reverse("quiz:quiz_round"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("quiz:login"), response.url)


class IndexViewTests(LoginRequiredTestMixin, TestCase):
    def test_index_lists_only_themes_of_active_questions(self):
        create_question(theme="Histoire")
        create_question(theme="Science", is_active=False)

        response = self.client.get(reverse("quiz:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Histoire")
        self.assertNotContains(response, "Science")

    def test_index_shows_interactive_menu_and_timer_choices(self):
        response = self.client.get(reverse("quiz:index"))

        self.assertContains(response, "Mode solo")
        self.assertContains(response, "Mode duel")
        self.assertContains(response, "Assistant IA")
        self.assertContains(response, "<details")
        self.assertContains(response, "10 secondes")
        self.assertContains(response, "30 secondes")
        self.assertContains(response, "Sans chrono")


class PrivateThemeVisibilityTests(TestCase):
    """Les questions IA ne sont visibles que par leur créateur et le personnel."""

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="owner", password="pass12345")
        self.other = User.objects.create_user(username="other", password="pass12345")
        self.staff = User.objects.create_user(
            username="staff", password="pass12345", is_staff=True
        )
        create_question(theme="Public")
        create_question(
            theme="Prive", source=Question.Source.AI, created_by=self.owner
        )
        create_question(theme="Orphelin", source=Question.Source.AI, created_by=None)

    def themes_seen(self) -> list[str]:
        response = self.client.get(reverse("quiz:index"))
        return list(response.context["themes"])

    def test_anonymous_only_sees_public_themes(self):
        response = self.client.get(reverse("quiz:index"))

        self.assertRedirects(
            response, f"{reverse('quiz:login')}?next={reverse('quiz:index')}"
        )

    def test_user_sees_public_and_own_ai_themes(self):
        self.client.force_login(self.owner)

        self.assertEqual(self.themes_seen(), ["Prive", "Public"])

    def test_user_does_not_see_other_users_ai_themes(self):
        self.client.force_login(self.other)

        self.assertEqual(self.themes_seen(), ["Public"])

    def test_staff_sees_every_theme_including_orphans(self):
        self.client.force_login(self.staff)

        self.assertEqual(self.themes_seen(), ["Orphelin", "Prive", "Public"])

    def test_user_cannot_start_a_round_on_a_foreign_private_theme(self):
        self.client.force_login(self.other)

        response = self.client.post(
            reverse("quiz:start_round"),
            {"theme": "Prive", "timer": TIMER_DEFAULT},
            follow=True,
        )

        self.assertContains(response, "Formulaire invalide")
        self.assertNotIn(SOLO_SESSION_KEY, self.client.session)


class StartRoundViewTests(LoginRequiredTestMixin, TestCase):
    def test_start_round_redirects_to_quiz_and_stores_state(self):
        create_question(theme="Art")

        response = self.client.post(
            reverse("quiz:start_round"), {"theme": "Art", "timer": TIMER_DEFAULT}
        )

        self.assertRedirects(response, reverse("quiz:quiz_round"))
        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["index"], 0)
        self.assertEqual(state["score"], 0)

    def test_invalid_theme_redirects_with_error(self):
        create_question(theme="Art")

        response = self.client.post(
            reverse("quiz:start_round"),
            {"theme": "Inconnu", "timer": TIMER_DEFAULT},
            follow=True,
        )

        self.assertRedirects(response, reverse("quiz:index"))
        self.assertContains(response, "Formulaire invalide")

    def test_empty_database_redirects_with_error(self):
        response = self.client.post(
            reverse("quiz:start_round"), {"theme": "", "timer": TIMER_DEFAULT}, follow=True
        )

        self.assertContains(response, "Aucune question disponible")

    def test_timer_choice_is_stored_and_remembered(self):
        create_question()

        self.client.post(
            reverse("quiz:start_round"), {"theme": "", "timer": "30"}
        )

        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["timer_choice"], "30")
        self.assertEqual(state["timer_seconds"], 30)
        self.assertEqual(self.client.session[TIMER_PREFERENCE_KEY], "30")

    def test_without_timer_the_countdown_is_disabled(self):
        create_question()

        self.client.post(reverse("quiz:start_round"), {"theme": "", "timer": "none"})
        response = self.client.get(reverse("quiz:quiz_round"))

        self.assertIsNone(self.client.session[SOLO_SESSION_KEY]["timer_seconds"])
        self.assertNotContains(response, "data-quiz-timer")
        self.assertNotContains(response, "timer.js")

    def test_timer_10_seconds_is_applied(self):
        create_question()

        self.client.post(reverse("quiz:start_round"), {"theme": "", "timer": "10"})
        response = self.client.get(reverse("quiz:quiz_round"))

        self.assertContains(response, 'data-duration="10"')
        self.assertContains(response, "timer.js")


class SoloRoundViewTests(LoginRequiredTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.question = create_question(correct="a", explanation="Explication test")
        self.client.post(
            reverse("quiz:start_round"), {"theme": "", "timer": TIMER_DEFAULT}
        )

    def test_round_displays_question(self):
        response = self.client.get(reverse("quiz:quiz_round"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.question.text)

    def test_correct_answer_updates_score_and_shows_feedback(self):
        self.client.post(reverse("quiz:quiz_round"), {"choice": "a"})

        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["score"], 1)

        response = self.client.get(reverse("quiz:quiz_round"))
        self.assertContains(response, "Bonne réponse")
        self.assertContains(response, "Explication test")

    def test_wrong_answer_does_not_update_score(self):
        self.client.post(reverse("quiz:quiz_round"), {"choice": "b"})

        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["score"], 0)

        response = self.client.get(reverse("quiz:quiz_round"))
        self.assertContains(response, "Mauvaise réponse")

    def test_duplicate_answer_is_ignored(self):
        self.client.post(reverse("quiz:quiz_round"), {"choice": "a"})
        self.client.post(reverse("quiz:quiz_round"), {"choice": "a"})

        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["score"], 1)
        self.assertEqual(len(state["answers"]), 1)

    def test_invalid_choice_is_rejected(self):
        response = self.client.post(
            reverse("quiz:quiz_round"), {"choice": "z"}, follow=True
        )

        self.assertContains(response, "réponse valide")
        self.assertEqual(self.client.session[SOLO_SESSION_KEY]["score"], 0)

    def test_next_requires_an_answer(self):
        response = self.client.post(reverse("quiz:quiz_round_next"), follow=True)

        self.assertContains(response, "Répondez à la question")

    def test_next_moves_to_results_and_clears_session(self):
        self.client.post(reverse("quiz:quiz_round"), {"choice": "a"})
        self.client.post(reverse("quiz:quiz_round_next"))

        response = self.client.get(reverse("quiz:quiz_round"))

        self.assertContains(response, "Round terminé")
        self.assertNotIn(SOLO_SESSION_KEY, self.client.session)


class StartDuelViewTests(LoginRequiredTestMixin, TestCase):
    def test_start_duel_redirects_and_stores_players(self):
        create_question()

        response = self.client.post(
            reverse("quiz:start_duel"),
            {
                "player1": "Alice",
                "player2": "Bob",
                "theme": "",
                "timer": TIMER_DEFAULT,
            },
        )

        self.assertRedirects(response, reverse("quiz:duel_play"))
        state = self.client.session[DUEL_SESSION_KEY]
        self.assertEqual(state["players"], {"p1": "Alice", "p2": "Bob"})

    def test_identical_player_names_are_rejected(self):
        create_question()

        response = self.client.post(
            reverse("quiz:start_duel"),
            {
                "player1": "Alice",
                "player2": "alice",
                "theme": "",
                "timer": TIMER_DEFAULT,
            },
            follow=True,
        )

        self.assertContains(response, "noms différents")
        self.assertNotIn(DUEL_SESSION_KEY, self.client.session)

    def test_duel_timer_is_stored(self):
        create_question()

        self.client.post(
            reverse("quiz:start_duel"),
            {
                "player1": "Alice",
                "player2": "Bob",
                "theme": "",
                "timer": "10",
            },
        )

        state = self.client.session[DUEL_SESSION_KEY]
        self.assertEqual(state["timer_seconds"], 10)
        response = self.client.get(reverse("quiz:duel_play"))
        self.assertContains(response, 'data-duration="10"')


class DuelViewTests(LoginRequiredTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        create_question(text="Question 1 ?", correct="a")
        create_question(text="Question 2 ?", correct="a")
        self.client.post(
            reverse("quiz:start_duel"),
            {
                "player1": "Alice",
                "player2": "Bob",
                "theme": "",
                "timer": TIMER_DEFAULT,
            },
        )

    def post_answer(self, choice, token=None, follow=False):
        if token is None:
            token = self.client.session[DUEL_SESSION_KEY]["turn_token"]
        return self.client.post(
            reverse("quiz:duel_play"),
            {"choice": choice, "turn_token": token},
            follow=follow,
        )

    def test_turn_alternates_between_players(self):
        response = self.client.get(reverse("quiz:duel_play"))
        self.assertContains(response, "Alice")

        self.post_answer("a")

        state = self.client.session[DUEL_SESSION_KEY]
        self.assertEqual(state["turn"], "p2")
        self.assertEqual(state["scores"], {"p1": 1, "p2": 0})

        response = self.client.get(reverse("quiz:duel_play"))
        self.assertContains(response, "Bob")

    def test_duplicate_post_does_not_count_for_next_player(self):
        token = self.client.session[DUEL_SESSION_KEY]["turn_token"]
        self.post_answer("a", token)
        self.post_answer("a", token)

        state = self.client.session[DUEL_SESSION_KEY]
        self.assertEqual(state["scores"], {"p1": 1, "p2": 0})
        self.assertEqual(state["turn"], "p2")

    def test_duel_runs_until_results(self):
        # Question 1 : Alice répond juste, Bob se trompe.
        self.post_answer("a")
        self.post_answer("b")
        # Question 2 : les deux répondent juste.
        self.post_answer("a")
        self.post_answer("a")

        response = self.client.get(reverse("quiz:duel_play"))

        self.assertContains(response, "Duel terminé")
        self.assertContains(response, "Alice gagne")
        self.assertNotIn(DUEL_SESSION_KEY, self.client.session)

    def test_invalid_choice_is_rejected(self):
        response = self.post_answer("z", follow=True)

        self.assertContains(response, "réponse valide")
        state = self.client.session[DUEL_SESSION_KEY]
        self.assertEqual(state["scores"], {"p1": 0, "p2": 0})
        self.assertEqual(state["turn"], "p1")


class SessionGuardTests(LoginRequiredTestMixin, TestCase):
    """Les vues de jeu redirigent quand aucune partie n'est en session."""

    def test_round_requires_active_game(self):
        response = self.client.get(reverse("quiz:quiz_round"))

        self.assertRedirects(response, reverse("quiz:index"))

    def test_duel_requires_active_game(self):
        response = self.client.get(reverse("quiz:duel_play"))

        self.assertRedirects(response, reverse("quiz:index"))


class HealthViewTests(TestCase):
    def test_health_endpoint(self):
        response = self.client.get(reverse("healthz"))

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok"})
