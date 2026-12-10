from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from .models import VisitLog

# Chemins ignorés pour éviter de polluer le journal avec des assets/pings.
_IGNORED_PREFIXES = ("/static/", "/media/", "/favicon.ico", "/healthz/", "/connexion/")
# Fenêtre de déduplication : une même visite n'est comptée qu'une fois par période.
_VISIT_WINDOW = timedelta(minutes=30)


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


def _already_logged_recently(request, ip_address: str | None) -> bool:
    """Évite de compter chaque changement de page comme une nouvelle visite."""
    since = timezone.now() - _VISIT_WINDOW
    qs = VisitLog.objects.filter(created_at__gte=since)

    user = getattr(request, "user", None)
    if getattr(user, "is_authenticated", False):
        if qs.filter(user=user).exists():
            return True
        # Si l'utilisateur vient de se connecter, la visite anonyme récente compte.
        if ip_address and qs.filter(ip_address=ip_address).exists():
            return True
        return False

    if ip_address:
        return qs.filter(ip_address=ip_address).exists()

    session_key = getattr(getattr(request, "session", None), "session_key", None)
    if session_key:
        # Fallback sans IP : on utilise l'empreinte navigateur sur la fenêtre.
        return qs.filter(
            ip_address__isnull=True,
            user__isnull=True,
            user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:300],
        ).exists()

    return False


class VisitLogMiddleware:
    """Enregistre les visites (entrée sur le site), pas chaque page consultée."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not _should_log(request):
            return response
        try:
            ip_address = _client_ip(request)
            if _already_logged_recently(request, ip_address):
                return response
            VisitLog.objects.create(
                path=(request.path or "")[:500],
                method=request.method[:10],
                status_code=getattr(response, "status_code", 0) or 0,
                ip_address=ip_address,
                user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:300],
                user=request.user if getattr(request.user, "is_authenticated", False) else None,
            )
        except Exception:
            # Le suivi ne doit jamais casser le site.
            pass
        return response
