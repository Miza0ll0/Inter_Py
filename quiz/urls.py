from django.contrib.auth import views as django_auth_views
from django.urls import path

from . import ai_views, analytics_views, auth_views, incognito_views, online_views, views
from .forms import LoginForm

app_name = "quiz"

urlpatterns = [
    path("", views.index, name="index"),
    path("presentation/", views.presentation, name="presentation"),
    path("start/", views.start_round, name="start_round"),
    path("round/", views.quiz_round, name="quiz_round"),
    path("round/next/", views.quiz_round_next, name="quiz_round_next"),
    path("duel/", views.start_duel, name="start_duel"),
    path("duel/play/", views.duel_play, name="duel_play"),
    # Duel en ligne (deux comptes, état partagé en base)
    path("duel/online/create/", online_views.create_duel, name="online_duel_create"),
    path("duel/online/join/", online_views.join_duel, name="online_duel_join"),
    path("duel/online/ai/", online_views.online_duel_ai, name="online_duel_ai"),
    path(
        "duel/online/<str:code>/state/",
        online_views.duel_state,
        name="online_duel_state",
    ),
    path(
        "duel/online/<str:code>/answer/",
        online_views.duel_answer,
        name="online_duel_answer",
    ),
    path("duel/online/<str:code>/", online_views.duel_room, name="online_duel_room"),
    # Comptes
    path(
        "connexion/",
        django_auth_views.LoginView.as_view(
            template_name="registration/login.html",
            redirect_authenticated_user=True,
            authentication_form=LoginForm,
        ),
        name="login",
    ),
    path("deconnexion/", auth_views.logout_view, name="logout"),
    path("inscription/", auth_views.signup, name="signup"),
    # Assistant IA
    path("ai/", ai_views.ai_home, name="ai_home"),
    path("ai/history/", ai_views.ai_history, name="ai_history"),
    path("ai/course/upload/", ai_views.ai_course_upload, name="ai_course_upload"),
    path("ai/course/clear/", ai_views.ai_course_clear, name="ai_course_clear"),
    path("ai/generate/", ai_views.ai_generate, name="ai_generate"),
    path("ai/generate/delete/", ai_views.ai_delete_batch, name="ai_delete_batch"),
    path("ai/chat/", ai_views.ai_chat, name="ai_chat"),
    path("ai/chat/clear/", ai_views.ai_clear_chat, name="ai_clear_chat"),
    path("ai/study-plan/", ai_views.ai_study_plan, name="ai_study_plan"),
    path("ai/hint/", ai_views.ai_hint, name="ai_hint"),
    path("ai/explain/", ai_views.ai_explain, name="ai_explain"),
    # Suivi des visites (admin)
    path("admin-visites/", analytics_views.visits_dashboard, name="visits_dashboard"),
    path("admin-visites/export/", analytics_views.export_data, name="export_data"),
    path("admin-visites/export-visites/", analytics_views.export_visits, name="export_visits"),
    path("admin-visites/import-visites/", analytics_views.import_visits, name="import_visits"),
    path("admin-visites/vider/", analytics_views.clear_visits, name="clear_visits"),
    path("visites/local-ip/", analytics_views.report_local_ip, name="report_local_ip"),
    path("admin-visites/import/", analytics_views.import_data, name="import_data"),

    # Zone administrateur « incognito » (les vues exigent is_staff).
    path("incognito/", incognito_views.incognito_home, name="incognito_home"),
    path("incognito/add/", incognito_views.incognito_add, name="incognito_add"),
    path("incognito/upload/", incognito_views.incognito_upload, name="incognito_upload"),
    path("incognito/delete/", incognito_views.incognito_delete, name="incognito_delete"),
    path(
        "incognito/delete-upload/",
        incognito_views.incognito_delete_upload,
        name="incognito_delete_upload",
    ),
]
