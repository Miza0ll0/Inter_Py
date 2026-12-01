from django import forms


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
