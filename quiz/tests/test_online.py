from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from quiz import online
from quiz.models import OnlineDuel, OnlineDuelAnswer, Question

from .factories import create_question


class OnlineDuelTestMixin:
    """Prépare deux comptes et un jeu de questions publiques."""

    def setUp(self):
        super().setUp()
        User = get_user_model()
        self.host = User.objects.create_user(username="alice", password="pass12345")
        self.guest = User.objects.create_user(username="bob", password="pass12345")
        self.outsider = User.objects.create_user(username="charlie", password="pass12345")

        self.host_client = Client()
        self.host_client.force_login(self.host)
        self.guest_client = Client()
        self.guest_client.force_login(self.guest)
        self.outsider_client = Client()
        self.outsider_client.force_login(self.outsider)

        self.q1 = create_question(
            text="Question 1 ?",
            correct="a",
            explanation="Explication de la question 1.",
        )
        self.q2 = create_question(
            text="Question 2 ?",
            correct="b",
            explanation="Explication de la question 2.",
        )

    def make_duel(self, status=OnlineDuel.Status.WAITING, with_guest=True, code="ABC123"):
        return OnlineDuel.objects.create(
            host=self.host,
            guest=self.guest if with_guest else None,
            code=code,
            theme="Test",
            question_ids=[self.q1.pk, self.q2.pk],
            status=status,
        )

    def room_url(self, duel):
        return reverse("quiz:online_duel_room", kwargs={"code": duel.code})

    def state_url(self, duel):
        return reverse("quiz:online_duel_state", kwargs={"code": duel.code})

    def answer_url(self, duel):
        return reverse("quiz:online_duel_answer", kwargs={"code": duel.code})

    def post_answer(self, client, duel, question, choice, follow=False):
        return client.post(
            self.answer_url(duel),
            {"question_id": question.pk, "choice": choice},
            follow=follow,
        )


class OnlineDuelCreateTests(OnlineDuelTestMixin, TestCase):
    def test_index_shows_online_duel_forms(self):
        response = self.host_client.get(reverse("quiz:index"))

        self.assertContains(response, "Duel en ligne")
        self.assertContains(response, "Créer le salon")
        self.assertContains(response, "Rejoindre le duel")

    def test_create_requires_login(self):
        response = Client().post(reverse("quiz:online_duel_create"), {"theme": ""})

        self.assertRedirects(
            response,
            f"{reverse('quiz:login')}?next={reverse('quiz:online_duel_create')}",
        )

    def test_create_makes_waiting_duel(self):
        response = self.host_client.post(reverse("quiz:online_duel_create"), {"theme": ""})

        duel = OnlineDuel.objects.get()
        self.assertRedirects(response, self.room_url(duel))
        self.assertEqual(duel.host, self.host)
        self.assertIsNone(duel.guest)
        self.assertEqual(duel.status, OnlineDuel.Status.WAITING)
        self.assertIn(self.q1.pk, duel.question_ids)
        self.assertIn(self.q2.pk, duel.question_ids)

    def test_create_ignores_private_ai_questions(self):
        private = create_question(
            text="Question privée ?",
            theme="Privé",
            source=Question.Source.AI,
            created_by=self.host,
        )

        response = self.host_client.post(reverse("quiz:online_duel_create"), {"theme": ""})

        duel = OnlineDuel.objects.get()
        self.assertRedirects(response, self.room_url(duel))
        self.assertNotIn(private.pk, duel.question_ids)

    def test_private_theme_cannot_be_selected(self):
        create_question(
            text="Question privée ?",
            theme="Privé",
            source=Question.Source.AI,
            created_by=self.host,
        )

        response = self.host_client.post(
            reverse("quiz:online_duel_create"), {"theme": "Privé"}, follow=True
        )

        self.assertContains(response, "Choisissez un thème valide")
        self.assertEqual(OnlineDuel.objects.count(), 0)

    def test_create_without_public_questions_redirects(self):
        Question.objects.all().delete()

        response = self.host_client.post(
            reverse("quiz:online_duel_create"), {"theme": ""}, follow=True
        )

        self.assertContains(response, "Aucune question publique")
        self.assertEqual(OnlineDuel.objects.count(), 0)


class OnlineDuelJoinTests(OnlineDuelTestMixin, TestCase):
    def test_guest_joins_with_lowercase_code(self):
        duel = self.make_duel(with_guest=False)

        response = self.guest_client.post(
            reverse("quiz:online_duel_join"), {"code": "abc123"}
        )

        duel.refresh_from_db()
        self.assertRedirects(response, self.room_url(duel))
        self.assertEqual(duel.guest, self.guest)
        self.assertEqual(duel.status, OnlineDuel.Status.ACTIVE)
        self.assertIsNotNone(duel.started_at)

    def test_host_cannot_join_own_duel(self):
        duel = self.make_duel(with_guest=False)

        response = self.host_client.post(
            reverse("quiz:online_duel_join"), {"code": duel.code}, follow=True
        )

        self.assertContains(response, "Vous avez créé ce duel")
        duel.refresh_from_db()
        self.assertEqual(duel.status, OnlineDuel.Status.WAITING)
        self.assertIsNone(duel.guest)

    def test_unknown_code_is_rejected(self):
        response = self.guest_client.post(
            reverse("quiz:online_duel_join"), {"code": "ZZZ999"}, follow=True
        )

        self.assertContains(response, "Aucun duel ne correspond")
        self.assertEqual(OnlineDuel.objects.count(), 0)

    def test_third_player_cannot_join_an_active_duel(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.outsider_client.post(
            reverse("quiz:online_duel_join"), {"code": duel.code}, follow=True
        )

        self.assertContains(response, "déjà commencé")
        duel.refresh_from_db()
        self.assertEqual(duel.guest, self.guest)

    def test_guest_can_reopen_an_already_joined_duel(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.guest_client.post(
            reverse("quiz:online_duel_join"), {"code": duel.code}
        )

        self.assertRedirects(response, self.room_url(duel))

    def test_join_lock_avoids_nullable_outer_join(self):
        """PostgreSQL refuse FOR UPDATE sur le côté nullable d'un LEFT JOIN.

        SQLite ne reproduit pas l'erreur, donc on vérifie ici que la requête
        verrouillée n'utilise pas select_related (qui joint guest, nullable).
        """
        duel = self.make_duel(with_guest=False)
        captured = {}
        original = OnlineDuel.objects.select_for_update

        def capture(*args, **kwargs):
            queryset = original(*args, **kwargs)
            captured["queryset"] = queryset
            return queryset

        with mock.patch.object(OnlineDuel.objects, "select_for_update", capture):
            online.join_duel(duel.code, self.guest)

        self.assertFalse(captured["queryset"].query.select_related)


class OnlineDuelRoomTests(OnlineDuelTestMixin, TestCase):
    def test_waiting_room_shows_shared_code(self):
        duel = self.make_duel(with_guest=False)

        response = self.host_client.get(self.room_url(duel))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Salon en attente")
        self.assertContains(response, duel.code)
        self.assertContains(response, "En attente d'un adversaire")

    def test_non_participant_gets_404(self):
        duel = self.make_duel()

        response = self.outsider_client.get(self.room_url(duel))

        self.assertEqual(response.status_code, 404)

    def test_active_room_does_not_reveal_correction(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.host_client.get(self.room_url(duel))

        self.assertContains(response, self.q1.text)
        self.assertNotContains(response, "Bonne réponse :")
        self.assertNotContains(response, self.q1.explanation)

    def test_finished_room_shows_scores_and_corrections(self):
        duel = self.make_duel(status=OnlineDuel.Status.FINISHED)
        OnlineDuelAnswer.objects.create(
            duel=duel, user=self.host, question=self.q1, choice="a"
        )
        OnlineDuelAnswer.objects.create(
            duel=duel, user=self.guest, question=self.q1, choice="b"
        )

        response = self.host_client.get(self.room_url(duel))

        self.assertContains(response, "Duel terminé")
        self.assertContains(response, "1/2")
        self.assertContains(response, "0/2")
        self.assertContains(response, "Bonne réponse :")
        self.assertContains(response, self.q1.explanation)


class OnlineDuelStateTests(OnlineDuelTestMixin, TestCase):
    def test_waiting_state_hides_question_and_result(self):
        duel = self.make_duel(with_guest=False)

        response = self.host_client.get(self.state_url(duel))

        self.assertEqual(response.status_code, 200)
        state = response.json()
        self.assertEqual(state["status"], "waiting")
        self.assertIsNone(state["guest_name"])
        self.assertIsNone(state["question"])
        self.assertIsNone(state["result"])

    def test_active_state_contains_no_score_or_correction(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.host_client.get(self.state_url(duel))

        state = response.json()
        self.assertEqual(state["status"], "active")
        self.assertEqual(state["question"]["id"], self.q1.pk)
        self.assertFalse(state["answered"])
        self.assertFalse(state["opponent_answered"])
        self.assertIsNone(state["result"])
        self.assertNotIn("correct", response.content.decode().lower())
        self.assertNotIn("explanation", response.content.decode().lower())

    def test_state_is_reserved_to_participants(self):
        duel = self.make_duel()

        response = self.outsider_client.get(self.state_url(duel))

        self.assertEqual(response.status_code, 404)

    def test_finished_state_reveals_scores_and_correction(self):
        duel = self.make_duel(status=OnlineDuel.Status.FINISHED)
        OnlineDuelAnswer.objects.create(
            duel=duel, user=self.host, question=self.q1, choice="a"
        )
        OnlineDuelAnswer.objects.create(
            duel=duel, user=self.guest, question=self.q1, choice="b"
        )

        state = self.host_client.get(self.state_url(duel)).json()

        self.assertEqual(state["result"]["host"]["score"], 1)
        self.assertEqual(state["result"]["guest"]["score"], 0)
        self.assertEqual(state["result"]["winner"], "host")
        self.assertEqual(len(state["result"]["review"]), 2)
        first = state["result"]["review"][0]
        self.assertEqual(first["correct_label"], "Réponse A")
        self.assertTrue(first["host_answer"]["is_correct"])
        self.assertFalse(first["guest_answer"]["is_correct"])


class OnlineDuelAnswerTests(OnlineDuelTestMixin, TestCase):
    def test_first_answer_waits_for_the_opponent(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.post_answer(self.host_client, duel, self.q1, "a")

        self.assertRedirects(response, self.room_url(duel))
        duel.refresh_from_db()
        self.assertEqual(duel.current_index, 0)
        self.assertEqual(duel.status, OnlineDuel.Status.ACTIVE)
        self.assertEqual(OnlineDuelAnswer.objects.count(), 1)

        room = self.host_client.get(self.room_url(duel))
        self.assertContains(room, "Réponse enregistrée")
        self.assertContains(room, "En attente de la réponse de votre adversaire")
        self.assertNotContains(room, "Bonne réponse :")

    def test_answer_lock_avoids_nullable_outer_join(self):
        """Même précaution que pour join_duel sous PostgreSQL."""
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)
        captured = {}
        original = OnlineDuel.objects.select_for_update

        def capture(*args, **kwargs):
            queryset = original(*args, **kwargs)
            captured["queryset"] = queryset
            return queryset

        with mock.patch.object(OnlineDuel.objects, "select_for_update", capture):
            online.submit_answer(duel, self.host, self.q1.pk, "a")

        self.assertFalse(captured["queryset"].query.select_related)

    def test_second_answer_advances_to_next_question(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)
        self.post_answer(self.host_client, duel, self.q1, "a")

        self.post_answer(self.guest_client, duel, self.q1, "b")

        duel.refresh_from_db()
        self.assertEqual(duel.current_index, 1)
        self.assertEqual(duel.status, OnlineDuel.Status.ACTIVE)
        room = self.guest_client.get(self.room_url(duel))
        self.assertContains(room, self.q2.text)
        self.assertNotContains(room, "Bonne réponse :")

    def test_duplicate_answer_is_idempotent(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        self.post_answer(self.host_client, duel, self.q1, "a")
        self.post_answer(self.host_client, duel, self.q1, "b")

        duel.refresh_from_db()
        self.assertEqual(duel.current_index, 0)
        self.assertEqual(OnlineDuelAnswer.objects.count(), 1)
        answer = OnlineDuelAnswer.objects.get()
        self.assertEqual(answer.choice, "a")

    def test_invalid_choice_is_rejected(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.post_answer(self.host_client, duel, self.q1, "z", follow=True)

        self.assertContains(response, "réponse valide")
        self.assertEqual(OnlineDuelAnswer.objects.count(), 0)
        duel.refresh_from_db()
        self.assertEqual(duel.current_index, 0)

    def test_question_must_be_the_current_one(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.post_answer(self.host_client, duel, self.q2, "b", follow=True)

        self.assertContains(response, "plus la question courante")
        self.assertEqual(OnlineDuelAnswer.objects.count(), 0)

    def test_answer_is_rejected_when_duel_is_finished(self):
        duel = self.make_duel(status=OnlineDuel.Status.FINISHED)

        response = self.post_answer(self.host_client, duel, self.q1, "a", follow=True)

        self.assertContains(response, "pas en cours")
        self.assertEqual(OnlineDuelAnswer.objects.count(), 0)

    def test_outsider_cannot_answer(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        response = self.outsider_client.post(
            self.answer_url(duel), {"question_id": self.q1.pk, "choice": "a"}
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(OnlineDuelAnswer.objects.count(), 0)

    def test_last_answer_finishes_and_reveals_everything(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)

        # Question 1 : Alice juste, Bob faux.
        self.post_answer(self.host_client, duel, self.q1, "a")
        self.post_answer(self.guest_client, duel, self.q1, "b")
        # Question 2 : Alice fausse, Bob juste.
        self.post_answer(self.host_client, duel, self.q2, "a")
        self.post_answer(self.guest_client, duel, self.q2, "b")

        duel.refresh_from_db()
        self.assertEqual(duel.status, OnlineDuel.Status.FINISHED)
        self.assertIsNotNone(duel.finished_at)
        self.assertEqual(duel.current_index, 2)

        state = self.host_client.get(self.state_url(duel)).json()
        self.assertEqual(state["result"]["host"]["score"], 1)
        self.assertEqual(state["result"]["guest"]["score"], 1)
        self.assertEqual(state["result"]["winner"], "tie")
        self.assertEqual(len(state["result"]["review"]), 2)

        room = self.host_client.get(self.room_url(duel))
        self.assertContains(room, "Duel terminé")
        self.assertContains(room, "Égalité")
        self.assertContains(room, "Bonne réponse :")
        self.assertContains(room, self.q1.explanation)
        self.assertContains(room, self.q2.explanation)


class OnlineDuelThemeAndTimerTests(OnlineDuelTestMixin, TestCase):
    def test_create_combines_multiple_themes(self):
        science = create_question(text="Science ?", theme="Science")
        history = create_question(text="Histoire ?", theme="Histoire")

        response = self.host_client.post(
            reverse("quiz:online_duel_create"),
            {"themes": ["Science", "Histoire"], "timer": "none"},
        )

        duel = OnlineDuel.objects.get()
        self.assertRedirects(response, self.room_url(duel))
        self.assertEqual(duel.themes, ["Science", "Histoire"])
        self.assertIn("Science", duel.theme)
        self.assertIn("Histoire", duel.theme)
        self.assertIn(science.pk, duel.question_ids)
        self.assertIn(history.pk, duel.question_ids)
        self.assertNotIn(self.q1.pk, duel.question_ids)

    def test_create_with_own_ai_questions_when_requested(self):
        private = create_question(
            text="Question privée ?",
            theme="Privé",
            source=Question.Source.AI,
            created_by=self.host,
        )

        response = self.host_client.post(
            reverse("quiz:online_duel_create"),
            {"themes": ["Privé"], "use_own_ai": "on", "timer": "none"},
        )

        duel = OnlineDuel.objects.get()
        self.assertRedirects(response, self.room_url(duel))
        self.assertIn(private.pk, duel.question_ids)

    def test_create_stores_custom_timer(self):
        response = self.host_client.post(
            reverse("quiz:online_duel_create"),
            {"themes": [], "timer": "10"},
        )

        duel = OnlineDuel.objects.get()
        self.assertRedirects(response, self.room_url(duel))
        self.assertEqual(duel.timer_choice, "10")

    def test_timer_starts_when_guest_joins(self):
        duel = self.make_duel(with_guest=False)
        duel.timer_choice = "10"
        duel.save(update_fields=("timer_choice",))

        self.guest_client.post(
            reverse("quiz:online_duel_join"), {"code": duel.code}
        )

        duel.refresh_from_db()
        self.assertIsNotNone(duel.question_started_at)

    def test_state_exposes_remaining_seconds(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)
        duel.timer_choice = "30"
        duel.question_started_at = timezone.now()
        duel.save(update_fields=("timer_choice", "question_started_at"))

        state = self.host_client.get(self.state_url(duel)).json()

        self.assertEqual(state["timer_seconds"], 30)
        self.assertIsNotNone(state["seconds_left"])
        self.assertLessEqual(state["seconds_left"], 30)
        self.assertGreaterEqual(state["seconds_left"], 0)

    def test_expired_timer_records_missing_answers_and_advances(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)
        duel.timer_choice = "10"
        duel.question_started_at = timezone.now() - timedelta(seconds=11)
        duel.save(update_fields=("timer_choice", "question_started_at"))

        state = self.host_client.get(self.state_url(duel)).json()

        self.assertEqual(state["question"]["id"], self.q2.pk)
        self.assertEqual(state["question_number"], 2)
        self.assertEqual(OnlineDuelAnswer.objects.filter(duel=duel).count(), 2)
        self.assertTrue(
            all(answer.choice == "" for answer in OnlineDuelAnswer.objects.filter(duel=duel))
        )

    def test_late_answer_is_rejected_after_timeout(self):
        duel = self.make_duel(status=OnlineDuel.Status.ACTIVE)
        duel.timer_choice = "10"
        duel.question_started_at = timezone.now() - timedelta(seconds=11)
        duel.save(update_fields=("timer_choice", "question_started_at"))

        response = self.post_answer(
            self.host_client, duel, self.q1, "a", follow=True
        )

        self.assertContains(response, "temps est écoulé")
        duel.refresh_from_db()
        self.assertEqual(duel.current_index, 1)
        self.assertEqual(OnlineDuelAnswer.objects.filter(duel=duel).count(), 2)


class OnlineDuelAiTests(OnlineDuelTestMixin, TestCase):
    def test_ai_generated_theme_opens_a_duel(self):
        payloads = [
            {
                "text": "Question IA ?",
                "choice_a": "A",
                "choice_b": "B",
                "choice_c": "C",
                "choice_d": "D",
                "correct": "a",
                "difficulty": "easy",
                "explanation": "Explication IA.",
                "is_active": True,
                "source": Question.Source.AI,
                "theme": "IA",
            }
        ]

        with (
            mock.patch("quiz.online_views.ai.ai_enabled", return_value=True),
            mock.patch("quiz.online_views.ai.enforce_rate_limit"),
            mock.patch(
                "quiz.online_views.ai.generate_questions",
                return_value=payloads,
            ) as generate,
        ):
            response = self.host_client.post(
                reverse("quiz:online_duel_ai"),
                {
                    "theme": "IA",
                    "difficulty": "easy",
                    "count": "1",
                    "timer": "15",
                },
            )

        duel = OnlineDuel.objects.get()
        self.assertRedirects(response, self.room_url(duel))
        self.assertEqual(duel.theme, "IA")
        self.assertEqual(duel.timer_choice, "15")
        self.assertEqual(len(duel.question_ids), 1)
        question = Question.objects.get(pk=duel.question_ids[0])
        self.assertEqual(question.theme, "IA")
        self.assertEqual(question.created_by, self.host)
        generate.assert_called_once_with("IA", "easy", 1)
