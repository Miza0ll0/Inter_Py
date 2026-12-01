from django.test import TestCase

from quiz.forms import StartDuelForm, StartRoundForm


class StartRoundFormTests(TestCase):
    def test_theme_choices_include_empty_option(self):
        form = StartRoundForm(themes=["Histoire", "Science"])

        self.assertEqual(
            list(form.fields["theme"].choices),
            [
                ("", "Tous les thèmes"),
                ("Histoire", "Histoire"),
                ("Science", "Science"),
            ],
        )

    def test_unknown_theme_is_rejected(self):
        form = StartRoundForm({"theme": "Inconnu"}, themes=["Histoire"])

        self.assertFalse(form.is_valid())


class StartDuelFormTests(TestCase):
    def test_empty_names_fall_back_to_defaults(self):
        form = StartDuelForm(
            {"player1": "  ", "player2": "", "theme": ""},
            themes=[],
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["player1"], "Joueur 1")
        self.assertEqual(form.cleaned_data["player2"], "Joueur 2")

    def test_names_are_stripped(self):
        form = StartDuelForm(
            {"player1": "  Alice  ", "player2": "Bob", "theme": ""},
            themes=[],
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["player1"], "Alice")

    def test_identical_names_are_rejected(self):
        form = StartDuelForm(
            {"player1": "Alex", "player2": " alex ", "theme": ""},
            themes=[],
        )

        self.assertFalse(form.is_valid())
        self.assertIn("noms différents", str(form.errors))
