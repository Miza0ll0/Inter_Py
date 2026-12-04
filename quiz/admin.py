from django.contrib import admin

from .models import OnlineDuel, OnlineDuelAnswer, Question


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        "short_text",
        "theme",
        "difficulty",
        "source",
        "created_by",
        "correct",
        "is_active",
        "updated_at",
    )
    list_filter = ("theme", "difficulty", "source", "created_by", "is_active")
    search_fields = ("text", "theme", "explanation")
    list_editable = ("is_active",)
    readonly_fields = ("created_at", "updated_at")
    ordering = ("theme", "id")
    fieldsets = (
        (
            "Question",
            {
                "fields": (
                    "text",
                    "theme",
                    "difficulty",
                    "source",
                    "created_by",
                    "is_active",
                )
            },
        ),
        (
            "Propositions",
            {
                "fields": (
                    "choice_a",
                    "choice_b",
                    "choice_c",
                    "choice_d",
                    "correct",
                )
            },
        ),
        (
            "Pédagogie",
            {"fields": ("explanation",)},
        ),
        (
            "Métadonnées",
            {
                "fields": ("created_at", "updated_at"),
                "classes": ("collapse",),
            },
        ),
    )

    @admin.display(description="Question", ordering="text")
    def short_text(self, obj: Question) -> str:
        return obj.text[:60]


class OnlineDuelAnswerInline(admin.TabularInline):
    model = OnlineDuelAnswer
    extra = 0
    readonly_fields = ("user", "question", "choice", "answered_at")
    can_delete = False


@admin.register(OnlineDuel)
class OnlineDuelAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "host",
        "guest",
        "theme",
        "timer_choice",
        "status",
        "current_index",
        "created_at",
    )
    list_filter = ("status", "timer_choice", "theme")
    search_fields = ("code", "host__username", "guest__username", "theme")
    readonly_fields = (
        "code",
        "created_at",
        "started_at",
        "question_started_at",
        "finished_at",
    )
    inlines = (OnlineDuelAnswerInline,)
