from django import forms

from .models import Question


class StartRoundForm(forms.Form):
    """Formulaire de démarrage d'une partie solo."""

    theme = forms.ChoiceField(label="Thème", required=False)

    def __init__(self, *args, themes=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["theme"].choices = [
            ("", "Tous les thèmes"),
            *[(theme, theme) for theme in themes],
        ]


class StartDuelForm(StartRoundForm):
    """Formulaire de démarrage d'un duel."""

    player1 = forms.CharField(
        label="Joueur 1",
        max_length=30,
        required=False,
        initial="Joueur 1",
    )
    player2 = forms.CharField(
        label="Joueur 2",
        max_length=30,
        required=False,
        initial="Joueur 2",
    )

    def clean(self):
        cleaned_data = super().clean()
        player1 = (cleaned_data.get("player1") or "").strip() or "Joueur 1"
        player2 = (cleaned_data.get("player2") or "").strip() or "Joueur 2"
        cleaned_data["player1"] = player1
        cleaned_data["player2"] = player2
        if player1.casefold() == player2.casefold():
            raise forms.ValidationError("Les deux joueurs doivent avoir des noms différents.")
        return cleaned_data


class AiGenerateForm(forms.Form):
    """Demande de génération de questions à l'IA."""

    theme = forms.CharField(label="Thème", max_length=100, required=False)
    difficulty = forms.ChoiceField(
        label="Difficulté",
        choices=Question.Difficulty.choices,
        initial=Question.Difficulty.MEDIUM,
    )
    count = forms.IntegerField(label="Nombre de questions", min_value=1, max_value=10, initial=5)


class AiImportForm(forms.Form):
    """Sélection des questions générées à importer dans la base."""

    selected = forms.MultipleChoiceField(label="Questions à importer", required=True)
    play_now = forms.BooleanField(label="Lancer une partie solo avec ces questions", required=False)

    def __init__(self, *args, drafts=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["selected"].choices = [
            (str(index), str(payload.get("text", f"Question {index + 1}"))[:120])
            for index, payload in enumerate(drafts)
        ]


class AiChatForm(forms.Form):
    """Message envoyé au tuteur de révision."""

    message = forms.CharField(
        label="Votre question",
        max_length=1000,
        widget=forms.Textarea(attrs={"rows": 3}),
    )


class AiStudyForm(forms.Form):
    """Demande de plan de révision personnalisé."""

    theme = forms.CharField(label="Sujet à réviser", max_length=100)
    minutes = forms.IntegerField(label="Durée (minutes)", min_value=15, max_value=180, initial=30)

