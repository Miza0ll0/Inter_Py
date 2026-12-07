from django.contrib import admin
from django.urls import include, path

from .views import health, robots_txt, sitemap_xml

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", health, name="healthz"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("sitemap.xml", sitemap_xml, name="sitemap_xml"),
    path("", include("quiz.urls")),
]
