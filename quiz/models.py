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


class OnlineDuel(models.Model):
    """Duel en ligne entre deux comptes, persisté en base.

    Contrairement au duel local stocké en session, l'état doit être partagé
    entre deux navigateurs. Les scores et les bonnes réponses ne sont exposés
    qu'une fois la partie terminée.
    """

    class Status(models.TextChoices):
        WAITING = "waiting", "En attente d'un adversaire"
        ACTIVE = "active", "En cours"
        FINISHED = "finished", "Terminée"

    code = models.CharField("code", max_length=8, unique=True)
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="créateur",
        on_delete=models.CASCADE,
        related_name="hosted_online_duels",
    )
    guest = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="adversaire",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="joined_online_duels",
    )
    theme = models.CharField("thème", max_length=100, blank=True)
    themes = models.JSONField("thèmes combinés", default=list, blank=True)
    question_ids = models.JSONField("questions", default=list)
    timer_choice = models.CharField("chronomètre", max_length=10, default="none")
    status = models.CharField(
        "statut",
        max_length=10,
        choices=Status.choices,
        default=Status.WAITING,
    )
    current_index = models.PositiveIntegerField("question courante", default=0)
    created_at = models.DateTimeField("créée le", auto_now_add=True)
    started_at = models.DateTimeField("démarrée le", null=True, blank=True)
    question_started_at = models.DateTimeField(
        "question commencée le", null=True, blank=True
    )
    finished_at = models.DateTimeField("terminée le", null=True, blank=True)

    class Meta:
        verbose_name = "duel en ligne"
        verbose_name_plural = "duels en ligne"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["status", "created_at"], name="quiz_online_status_idx"),
        ]

    def __str__(self) -> str:
        return f"Duel {self.code} ({self.get_status_display()})"

    def is_participant(self, user) -> bool:
        user_id = getattr(user, "pk", None)
        return bool(user_id) and user_id in {self.host_id, self.guest_id}


class OnlineDuelAnswer(models.Model):
    """Réponse d'un joueur à une question d'un duel en ligne."""

    duel = models.ForeignKey(
        OnlineDuel,
        verbose_name="duel",
        on_delete=models.CASCADE,
        related_name="answers",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="joueur",
        on_delete=models.CASCADE,
        related_name="online_duel_answers",
    )
    question = models.ForeignKey(
        Question,
        verbose_name="question",
        on_delete=models.CASCADE,
        related_name="online_duel_answers",
    )
    choice = models.CharField("réponse", max_length=1)
    answered_at = models.DateTimeField("répondue le", auto_now_add=True)

    class Meta:
        verbose_name = "réponse de duel en ligne"
        verbose_name_plural = "réponses de duel en ligne"
        constraints = [
            models.UniqueConstraint(
                fields=("duel", "user", "question"),
                name="quiz_unique_online_answer",
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} — {self.duel.code} — {self.choice}"

class VisitLog(models.Model):
    """Trace une visite de page pour le suivi admin (IP, chemin, horodatage)."""

    path = models.CharField("chemin", max_length=500)
    method = models.CharField("méthode", max_length=10, default="GET")
    status_code = models.PositiveSmallIntegerField("code statut", default=200)
    ip_address = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    local_ip = models.GenericIPAddressField("IP locale (WebRTC)", null=True, blank=True)
    user_agent = models.CharField("navigateur", max_length=300, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="utilisateur",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="visit_logs",
    )
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "visite"
        verbose_name_plural = "visites"
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=["-created_at"], name="quiz_visit_created_idx"),
            models.Index(fields=["ip_address", "-created_at"], name="quiz_visit_ip_idx"),
            models.Index(fields=["path", "-created_at"], name="quiz_visit_path_idx"),
        ]

    def __str__(self) -> str:
        who = self.ip_address or "inconnu"
        return f"{who} {self.path}"
