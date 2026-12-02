from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Question(models.Model):
    """Question à choix multiple avec une seule bonne réponse."""

    class Difficulty(models.TextChoices):
        EASY = "easy", "Facile"
        MEDIUM = "medium", "Moyen"
        HARD = "hard", "Difficile"

    class CorrectChoice(models.TextChoices):
        A = "a", "A"
        B = "b", "B"
        C = "c", "C"
        D = "d", "D"

    text = models.TextField("énoncé")
    choice_a = models.CharField("proposition A", max_length=255)
    choice_b = models.CharField("proposition B", max_length=255)
    choice_c = models.CharField("proposition C", max_length=255, blank=True)
    choice_d = models.CharField("proposition D", max_length=255, blank=True)
    correct = models.CharField("bonne réponse", max_length=1, choices=CorrectChoice.choices)

    theme = models.CharField("thème", max_length=100, blank=True)
    difficulty = models.CharField(
        "difficulté",
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
    )
    explanation = models.TextField("explication", blank=True)
    is_active = models.BooleanField("active", default=True)

    class Source(models.TextChoices):
        MANUAL = "manual", "Manuel"
        IMPORT = "import", "Import"
        AI = "ai", "IA"

    source = models.CharField(
        "origine",
        max_length=10,
        choices=Source.choices,
        default=Source.MANUAL,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="créée par",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="quiz_questions",
    )

    created_at = models.DateTimeField("créée le", default=timezone.now, editable=False)
    updated_at = models.DateTimeField("modifiée le", auto_now=True)

    class Meta:
        verbose_name = "question"
        verbose_name_plural = "questions"
        ordering = ("theme", "id")
        indexes = [
            models.Index(fields=["is_active", "theme"], name="quiz_q_active_theme_idx"),
            models.Index(fields=["theme", "difficulty"], name="quiz_q_theme_diff_idx"),
        ]

    def choices(self) -> list[tuple[str, str]]:
        """Propositions non vides, au format attendu par les templates."""
        items = [("a", self.choice_a), ("b", self.choice_b)]
        if self.choice_c:
            items.append(("c", self.choice_c))
        if self.choice_d:
            items.append(("d", self.choice_d))
        return items

    def correct_label(self) -> str:
        """Libellé de la bonne réponse (ou ``N/A`` si incohérent)."""
        return dict(self.choices()).get(self.correct, "N/A")

    def is_correct(self, choice: str | None) -> bool:
        return choice == self.correct

    def clean(self) -> None:
        super().clean()
        if self.correct not in dict(self.choices()):
            raise ValidationError(
                {"correct": "La bonne réponse doit correspondre à une proposition non vide."}
            )

    def __str__(self) -> str:
        return f"{self.text[:50]}…" if len(self.text) > 50 else self.text
