from django.test import TestCase

from quiz import services
from quiz.constants import DUEL_SESSION_KEY, SOLO_SESSION_KEY

from .factories import create_question


class QuestionSelectionTests(TestCase):
    def test_available_themes_are_sorted_and_exclude_blank_and_inactive(self):
        create_question(theme="Science")
        create_question(theme="Histoire")
        create_question(theme="")
        create_question(theme="Inactif", is_active=False)

        self.assertEqual(services.available_themes(), ["Histoire", "Science"])

    def test_pick_question_ids_respects_theme_and_size(self):
        created = [create_question(theme="Science") for _ in range(3)]
        create_question(theme="Histoire")

        ids = services.pick_question_ids("Science", size=2)

        self.assertEqual(len(ids), 2)
        self.assertTrue(set(ids) <= {question.pk for question in created})

    def test_pick_question_ids_ignores_inactive_questions(self):
        create_question(is_active=False)

        self.assertEqual(services.pick_question_ids(), [])

    def test_pick_question_ids_returns_everything_when_stock_is_small(self):
        create_question()
        create_question()

        self.assertEqual(len(services.pick_question_ids(size=10)), 2)


class SoloRoundServiceTests(TestCase):
    def test_start_solo_round_initialises_session(self):
        create_question(theme="Art")
        session = {}

        started = services.start_solo_round(session, "Art")

        self.assertTrue(started)
        self.assertIn(SOLO_SESSION_KEY, session)
        self.assertEqual(session[SOLO_SESSION_KEY]["score"], 0)
        self.assertEqual(len(session[SOLO_SESSION_KEY]["question_ids"]), 1)

    def test_start_solo_round_fails_without_questions(self):
        session = {}

        self.assertFalse(services.start_solo_round(session, "Vide"))
        self.assertNotIn(SOLO_SESSION_KEY, session)

    def test_solo_result_percentage(self):
        state = {"question_ids": [1, 2, 3, 4], "score": 3}

        result = services.solo_result(state)

        self.assertEqual(result.total, 4)
        self.assertEqual(result.percentage, 75.0)

    def test_timer_choice_is_converted_to_seconds(self):
        create_question()
        session = {}

        services.start_solo_round(session, "", "30")

        state = session[SOLO_SESSION_KEY]
        self.assertEqual(state["timer_choice"], "30")
        self.assertEqual(state["timer_seconds"], 30)
        self.assertEqual(services.round_timer_seconds(state), 30)

    def test_none_timer_disables_countdown(self):
        create_question()
        session = {}

        services.start_solo_round(session, "", "none")

        self.assertIsNone(session[SOLO_SESSION_KEY]["timer_seconds"])
        self.assertIsNone(services.round_timer_seconds(session[SOLO_SESSION_KEY]))

    def test_round_timer_seconds_falls_back_for_old_sessions(self):
        self.assertEqual(services.round_timer_seconds({}), 15)
        self.assertEqual(services.round_timer_seconds({"timer_choice": "10"}), 10)

    def test_solo_round_with_ids_keeps_timer(self):
        session = {}

        services.start_solo_round_with_ids(session, [1, 2], "10")

        self.assertEqual(session[SOLO_SESSION_KEY]["timer_seconds"], 10)
        self.assertEqual(
            session[SOLO_SESSION_KEY]["question_ids"], [1, 2]
        )


class DuelServiceTests(TestCase):
    def test_start_duel_initialises_players_and_scores(self):
        create_question()
        session = {}

        started = services.start_duel(session, "Alice", "Bob")

        self.assertTrue(started)
        state = session[DUEL_SESSION_KEY]
        self.assertEqual(state["players"], {"p1": "Alice", "p2": "Bob"})
        self.assertEqual(state["scores"], {"p1": 0, "p2": 0})
        self.assertEqual(state["turn"], "p1")

    def test_record_duel_answer_alternates_turns_and_advances_question(self):
        create_question()
        create_question()
        session = {}
        services.start_duel(session, "Alice", "Bob")
        state = session[DUEL_SESSION_KEY]

        services.record_duel_answer(state, True, state["turn_token"])
        self.assertEqual(state["scores"], {"p1": 1, "p2": 0})
        self.assertEqual(state["turn"], "p2")
        self.assertEqual(state["index"], 0)

        services.record_duel_answer(state, False, state["turn_token"])
        self.assertEqual(state["scores"], {"p1": 1, "p2": 0})
        self.assertEqual(state["turn"], "p1")
        self.assertEqual(state["index"], 1)

    def test_record_duel_answer_rejects_duplicate_turn(self):
        create_question()
        session = {}
        services.start_duel(session, "Alice", "Bob")
        state = session[DUEL_SESSION_KEY]
        first_token = state["turn_token"]

        self.assertTrue(services.record_duel_answer(state, True, first_token))
        self.assertFalse(services.record_duel_answer(state, True, first_token))
        self.assertEqual(state["scores"], {"p1": 1, "p2": 0})
        self.assertEqual(state["turn"], "p2")

    def test_record_duel_answer_rejects_missing_token(self):
        create_question()
        session = {}
        services.start_duel(session, "Alice", "Bob")
        state = session[DUEL_SESSION_KEY]

        self.assertFalse(services.record_duel_answer(state, True, None))
        self.assertEqual(state["scores"], {"p1": 0, "p2": 0})

    def test_duel_result_percentages(self):
        state = {
            "question_ids": list(range(10)),
            "scores": {"p1": 8, "p2": 5},
        }

        result = services.duel_result(state)

        self.assertEqual(result.p1_pct, 80.0)
        self.assertEqual(result.p2_pct, 50.0)
