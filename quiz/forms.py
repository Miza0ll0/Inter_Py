from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .constants import TIMER_CHOICES, TIMER_DEFAULT
from .models import Question


class StartRoundForm(forms.Form):
    """Formulaire de démarrage d'une partie solo."""

    theme = forms.ChoiceField(label="Thème", required=False)
    timer = forms.ChoiceField(
        label="Chronomètre",
        choices=TIMER_CHOICES,
        initial=TIMER_DEFAULT,
    )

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


ONLINE_TIMER_DEFAULT = "none"


class OnlineDuelCreateForm(forms.Form):
    """Création d'un salon de duel en ligne (questions publiques ou IA du créateur)."""

    theme = forms.ChoiceField(label="Thème principal", required=False)
    themes = forms.MultipleChoiceField(
        label="Combiner plusieurs thèmes",
        required=False,
        widget=forms.SelectMultiple(attrs={"size": 6}),
    )
    timer = forms.ChoiceField(
        label="Chronomètre",
        choices=TIMER_CHOICES,
        required=False,
    )
    use_own_ai = forms.BooleanField(
        label="Utiliser aussi mes questions IA",
        required=False,
    )

    def __init__(self, *args, themes=(), own_themes=(), **kwargs):
        super().__init__(*args, **kwargs)
        public_themes = list(dict.fromkeys(item for item in themes if item))
        own = [
            item
            for item in dict.fromkeys(own_themes)
            if item and item not in public_themes
        ]
        self._own_themes = set(own)
        choices = [*public_themes, *own]
        self.fields["theme"].choices = [
            ("", "Tous les thèmes"),
            *[(item, item) for item in choices],
        ]
        self.fields["themes"].choices = [(item, item) for item in choices]
        self.fields["timer"].initial = ONLINE_TIMER_DEFAULT

    def clean(self):
        cleaned_data = super().clean()
        selected: list[str] = []
        primary = (cleaned_data.get("theme") or "").strip()
        if primary:
            selected.append(primary)
        for value in cleaned_data.get("themes") or []:
            value = str(value).strip()
            if value and value not in selected:
                selected.append(value)

        if not cleaned_data.get("use_own_ai"):
            private = [value for value in selected if value in self._own_themes]
            if private:
                self.add_error(
                    "themes",
                    "Cochez « Utiliser aussi mes questions IA » pour jouer "
                    "un thème privé.",
                )

        cleaned_data["selected_themes"] = selected
        cleaned_data["timer_choice"] = cleaned_data.get("timer") or ONLINE_TIMER_DEFAULT
        return cleaned_data


class OnlineDuelAiForm(forms.Form):
    """Génère un thème avec l'IA puis ouvre directement le salon de duel."""

    theme = forms.CharField(label="Thème à générer", max_length=100)
    difficulty = forms.ChoiceField(
        label="Difficulté",
        choices=Question.Difficulty.choices,
        initial=Question.Difficulty.MEDIUM,
    )
    count = forms.IntegerField(
        label="Nombre de questions",
        min_value=1,
        max_value=10,
        initial=5,
    )
    timer = forms.ChoiceField(
        label="Chronomètre",
        choices=TIMER_CHOICES,
        required=False,
    )

    def clean(self):
        cleaned_data = super().clean()
        cleaned_data["timer_choice"] = (
            cleaned_data.get("timer") or ONLINE_TIMER_DEFAULT
        )
        return cleaned_data


class OnlineDuelJoinForm(forms.Form):
    """Rejoindre un duel en ligne avec le code partagé par le créateur."""

    code = forms.CharField(
        label="Code du duel",
        max_length=8,
        min_length=4,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Ex. ABC123",
                "autocomplete": "off",
                "autocapitalize": "characters",
                "spellcheck": "false",
            }
        ),
    )

    def clean_code(self):
        code = "".join(
            character
            for character in self.cleaned_data["code"].upper()
            if character.isalnum()
        )
        if len(code) < 4:
            raise forms.ValidationError("Le code doit contenir au moins 4 caractères.")
        return code


class AiGenerateForm(forms.Form):
    """Demande de génération de questions directement enregistrées en base."""

    theme = forms.CharField(label="Thème", max_length=100, required=False)
    difficulty = forms.ChoiceField(
        label="Difficulté",
        choices=Question.Difficulty.choices,
        initial=Question.Difficulty.MEDIUM,
    )
    count = forms.IntegerField(label="Nombre de questions", min_value=1, max_value=10, initial=5)
    play_now = forms.BooleanField(
        label="Lancer une partie solo avec ces questions",
        required=False,
    )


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


class CourseUploadForm(forms.Form):
    """Fichier de cours (PDF, DOCX ou texte) utilisé comme source des questions."""

    file = forms.FileField(
        label="Fichier de cours",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.docx,.txt,.md"}),
    )


class LoginForm(AuthenticationForm):
    """Formulaire de connexion avec libell?s et attributs UI."""

    username = forms.CharField(
        label="Nom d'utilisateur",
        widget=forms.TextInput(attrs={
            "autofocus": True,
            "autocomplete": "username",
            "placeholder": "Votre nom d'utilisateur",
        }),
    )
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password",
            "placeholder": "Votre mot de passe",
        }),
    )


class SignUpForm(UserCreationForm):
    """Cr?ation d'un compte joueur."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Nom d'utilisateur"
        self.fields["username"].help_text = "Lettres, chiffres et caract?res @/./+/-/_ uniquement."
        self.fields["username"].widget.attrs.update({
            "autofocus": True,
            "autocomplete": "username",
            "placeholder": "Choisissez un nom d'utilisateur",
        })
        self.fields["password1"].label = "Mot de passe"
        self.fields["password1"].widget.attrs.update({
            "autocomplete": "new-password",
            "placeholder": "Cr?ez un mot de passe",
        })
        self.fields["password2"].label = "Confirmer le mot de passe"
        self.fields["password2"].widget.attrs.update({
            "autocomplete": "new-password",
            "placeholder": "Confirmez le mot de passe",
        })


class QuestionForm(forms.Form):
    """Ajout manuel d'une question dans la zone administrateur."""

    text = forms.CharField(label="Énoncé", widget=forms.Textarea(attrs={"rows": 3}))
    choice_a = forms.CharField(label="Proposition A", max_length=255)
    choice_b = forms.CharField(label="Proposition B", max_length=255)
    choice_c = forms.CharField(label="Proposition C", max_length=255, required=False)
    choice_d = forms.CharField(label="Proposition D", max_length=255, required=False)
    correct = forms.ChoiceField(label="Bonne réponse", choices=Question.CorrectChoice.choices)
    theme = forms.CharField(label="Thème", max_length=100, required=False)
    difficulty = forms.ChoiceField(
        label="Difficulté",
        choices=Question.Difficulty.choices,
        initial=Question.Difficulty.MEDIUM,
    )
    explanation = forms.CharField(
        label="Explication",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    is_active = forms.BooleanField(label="Active", required=False, initial=True)

    def clean(self):
        cleaned_data = super().clean()
        correct = cleaned_data.get("correct")
        if correct and not cleaned_data.get(f"choice_{correct}"):
            self.add_error(
                "correct", "La bonne réponse doit correspondre à une proposition non vide."
            )
        return cleaned_data


class UploadQuestionsForm(forms.Form):
    """Téléversement d'un fichier CSV ou JSON de questions."""

    file = forms.FileField(label="Fichier CSV ou JSON")


class DeleteQuestionsForm(forms.Form):
    """Sélection de questions à supprimer."""

    selected = forms.MultipleChoiceField(label="Questions à supprimer", required=True)

    def __init__(self, *args, questions=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["selected"].choices = [
            (str(question.pk), f"{question.theme or 'Sans thème'} — {question.text[:80]}")
            for question in questions
        ]
