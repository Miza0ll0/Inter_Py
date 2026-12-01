"""Vues transverses au projet (santé, erreurs)."""

from django.db import connection
from django.http import JsonResponse


def health(request):
    """Sonde de disponibilité utilisée par les plateformes d'hébergement."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # pragma: no cover - dépend de l'infrastructure
        return JsonResponse({"status": "error"}, status=503)
    return JsonResponse({"status": "ok"})
