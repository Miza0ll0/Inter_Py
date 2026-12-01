from django.contrib import admin
from django.urls import include, path

from .views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", health, name="healthz"),
    path("", include("quiz.urls")),
]
