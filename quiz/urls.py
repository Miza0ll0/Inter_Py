from django.urls import path

from . import ai_views, views

app_name = "quiz"

urlpatterns = [
    path("", views.index, name="index"),
    path("start/", views.start_round, name="start_round"),
    path("round/", views.quiz_round, name="quiz_round"),
    path("round/next/", views.quiz_round_next, name="quiz_round_next"),
    path("duel/", views.start_duel, name="start_duel"),
    path("duel/play/", views.duel_play, name="duel_play"),
    # Assistant IA
    path("ai/", ai_views.ai_home, name="ai_home"),
    path("ai/generate/", ai_views.ai_generate, name="ai_generate"),
    path("ai/import/", ai_views.ai_import, name="ai_import"),
    path("ai/chat/", ai_views.ai_chat, name="ai_chat"),
    path("ai/chat/clear/", ai_views.ai_clear_chat, name="ai_clear_chat"),
    path("ai/study-plan/", ai_views.ai_study_plan, name="ai_study_plan"),
    path("ai/hint/", ai_views.ai_hint, name="ai_hint"),
    path("ai/explain/", ai_views.ai_explain, name="ai_explain"),
]
