from __future__ import annotations

from .models import VisitLog

# Chemins ignorés pour éviter de polluer le journal avec des assets.
_IGNORED_PREFIXES = ("/static/", "/media/", "/favicon.ico", "/healthz/", "/connexion/")


def _client_ip(request) -> str | None:
    """Retourne la meilleure IP cliente disponible.

    Sur Render, l'adresse réelle est transmise via X-Forwarded-For.
    On ne fait pas confiance à cet en-tête en dehors d'un proxy, mais le
    journal reste réservé à l'admin.
    """
    forwarded = (request.META.get("HTTP_X_FORWARDED_FOR") or "").strip()
    if forwarded:
        # Le premier élément est l'IP d'origine.
        return forwarded.split(",")[0].strip() or None
    return (request.META.get("REMOTE_ADDR") or "").strip() or None


def _should_log(request) -> bool:
    if request.method not in {"GET", "HEAD"}:
        return False
    path = request.path or ""
    return not any(path.startswith(prefix) for prefix in _IGNORED_PREFIXES)


class VisitLogMiddleware:
    """Enregistre les visites de pages pour le tableau de suivi admin."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not _should_log(request):
            return response
        try:
            VisitLog.objects.create(
                path=(request.path or "")[:500],
                method=request.method[:10],
                status_code=getattr(response, "status_code", 0) or 0,
                ip_address=_client_ip(request),
                user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:300],
                user=request.user if getattr(request.user, "is_authenticated", False) else None,
            )
        except Exception:
            # Le suivi ne doit jamais casser le site.
            pass
        return response
