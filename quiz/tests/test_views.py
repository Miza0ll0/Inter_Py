from django.test import TestCase
from django.urls import reverse

from quiz.constants import DUEL_SESSION_KEY, SOLO_SESSION_KEY

from .factories import create_question


class IndexViewTests(TestCase):
    def test_index_lists_only_themes_of_active_questions(self):
        create_question(theme="Histoire")
        create_question(theme="Science", is_active=False)

        response = self.client.get(reverse("quiz:index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Histoire")
        self.assertNotContains(response, "Science")


class StartRoundViewTests(TestCase):
    def test_start_round_redirects_to_quiz_and_stores_state(self):
        create_question(theme="Art")

        response = self.client.post(reverse("quiz:start_round"), {"theme": "Art"})

        self.assertRedirects(response, reverse("quiz:quiz_round"))
        state = self.client.session[SOLO_SESSION_KEY]
        self.assertEqual(state["index"], 0)
        self.assertEqual(state["score"], 0)

    def test_invalid_theme_redirects_with_error(self):
        create_question(theme="Art")

        response = self.client.post(
            reverse("quiz:start_round"), {"theme": "Inconnu"}, follow=True
        )

        self.assertRedirects(response, reverse("quiz:index"))
        self.assertContains(response, "Formulaire invalide")

    def test_empty_database_redirects_with_error(self):
        response = self.client.post(reverse("quiz:start_round"), {"theme": ""}, follow=True)

        self.assertContains(response, "Aucune question disponible")


class SoloRoundViewTests(TestCase):
    def setUp(self):
        self.question = create_question(correct="a", explanation="Explication test")
        self.client.post(reverse("quiz:start_round"), {"theme": ""})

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


class StartDuelViewTests(TestCase):
    def test_start_duel_redirects_and_stores_players(self):
        create_question()

        response = self.client.post(
            reverse("quiz:start_duel"),
            {"player1": "Alice", "player2": "Bob", "theme": ""},
        )

        self.assertRedirects(response, reverse("quiz:duel_play"))
        state = self.client.session[DUEL_SESSION_KEY]
        self.assertEqual(state["players"], {"p1": "Alice", "p2": "Bob"})

    def test_identical_player_names_are_rejected(self):
        create_question()

        response = self.client.post(
            reverse("quiz:start_duel"),
            {"player1": "Alice", "player2": "alice", "theme": ""},
            follow=True,
        )

        self.assertContains(response, "noms différents")
        self.assertNotIn(DUEL_SESSION_KEY, self.client.session)


class DuelViewTests(TestCase):
    def setUp(self):
        create_question(text="Question 1 ?", correct="a")
        create_question(text="Question 2 ?", correct="a")
        self.client.post(
            reverse("quiz:start_duel"),
            {"player1": "Alice", "player2": "Bob", "theme": ""},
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


class SessionGuardTests(TestCase):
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
