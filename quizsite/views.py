"""Vues transverses au projet (sant├®, SEO, erreurs)."""

from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils.html import escape
from django.views.decorators.http import require_GET


def health(request):
    """Sonde de disponibilit├® utilis├®e par les plateformes d'h├®bergement."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # pragma: no cover - d├®pend de l'infrastructure
        return JsonResponse({"status": "error"}, status=503)
    return JsonResponse({"status": "ok"})


@require_GET
def robots_txt(request):
    """Indique aux moteurs les pages publiques et les espaces priv├®s."""
    sitemap_url = request.build_absolute_uri(reverse("sitemap_xml"))
    content = "\n".join(
        [
            "User-agent: *",
            "Allow: /presentation/",
            "Allow: /connexion/",
            "Allow: /inscription/",
            "Disallow: /admin/",
            "Disallow: /incognito/",
            "Disallow: /duel/",
            "Disallow: /ai/",
            "Disallow: /round/",
            "Disallow: /start/",
            "Disallow: /deconnexion/",
            "Disallow: /healthz/",
            f"Sitemap: {sitemap_url}",
        ]
    )
    return HttpResponse(content + "\n", content_type="text/plain; charset=utf-8")


@require_GET
def sitemap_xml(request):
    """Sitemap des seules pages publiques indexables."""
    page_names = ("presentation", "login", "signup")
    entries = "".join(
        f"<url><loc>{escape(request.build_absolute_uri(reverse(f'quiz:{name}')))}</loc></url>"
        for name in page_names
    )
    content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"{entries}"
        "</urlset>"
    )
    return HttpResponse(content, content_type="application/xml; charset=utf-8")
