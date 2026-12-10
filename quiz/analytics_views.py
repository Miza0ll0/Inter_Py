from __future__ import annotations

import csv
import ipaddress
import json
import tempfile
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.management import call_command
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import VisitLog


def _client_ip(request) -> str | None:
    forwarded = (request.META.get("HTTP_X_FORWARDED_FOR") or "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip() or None
    return (request.META.get("REMOTE_ADDR") or "").strip() or None


@staff_member_required
@require_GET
def visits_dashboard(request):
    """Tableau de suivi des visites, réservé à l'administration."""
    now = timezone.now()
    since_30 = now - timedelta(days=30)
    recent_qs = VisitLog.objects.all()
    last_30 = recent_qs.filter(created_at__gte=since_30)

    total_visits = recent_qs.count()
    visits_30 = last_30.count()
    unique_ips_30 = (
        last_30.exclude(ip_address__isnull=True)
        .exclude(ip_address="")
        .values("ip_address")
        .distinct()
        .count()
    )

    # Visites par jour (30 derniers jours) pour le graphique.
    by_day = (
        last_30.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    counts_by_day = {row["day"]: row["count"] for row in by_day}
    day_rows = []
    max_count = 0
    for offset in range(29, -1, -1):
        day = (now - timedelta(days=offset)).date()
        count = counts_by_day.get(day, 0)
        max_count = max(max_count, count)
        day_rows.append({"day": day, "label": day.strftime("%d/%m"), "count": count})
    for row in day_rows:
        row["percent"] = int((row["count"] / max_count) * 100) if max_count else 0

    # Pages les plus visitées (30 jours).
    top_pages = list(
        last_30.values("path").annotate(count=Count("id")).order_by("-count", "path")[:10]
    )
    top_max = max((row["count"] for row in top_pages), default=0)
    for row in top_pages:
        row["percent"] = int((row["count"] / top_max) * 100) if top_max else 0

    # Dernières visites détaillées (pour vérification d'une IP précise).
    latest = list(recent_qs.select_related("user")[:100])

    context = {
        "total_visits": total_visits,
        "visits_30": visits_30,
        "unique_ips_30": unique_ips_30,
        "day_rows": day_rows,
        "max_day_count": max_count,
        "top_pages": top_pages,
        "latest_visits": latest,
    }
    return render(request, "quiz/visits.html", context)


@staff_member_required
@require_http_methods(["POST"])
def clear_visits(request):
    """Supprime tout le journal des visites (action admin confirmée)."""
    confirm = (request.POST.get("confirm_clear") or "").strip()
    if confirm != "VIDER":
        messages.error(request, "Confirmation invalide. Tapez VIDER pour supprimer les visites.")
        return redirect("quiz:visits_dashboard")

    deleted, _ = VisitLog.objects.all().delete()
    messages.success(request, f"Journal des visites réinitialisé ({deleted} entrée(s) supprimée(s)).")
    return redirect("quiz:visits_dashboard")


@staff_member_required
@require_GET
def export_visits(request):
    """Exporte le journal des visites en CSV (réservé à l'administration)."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    filename = f"visites_{timezone.now().strftime('%Y%m%d_%H%M%S')}.csv"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")  # BOM UTF-8 pour Excel

    writer = csv.writer(response)
    writer.writerow(["Date", "IP publique", "IP locale", "Chemin", "Méthode", "Statut", "Utilisateur", "Navigateur"])
    for visit in VisitLog.objects.select_related("user").order_by("-created_at"):
        writer.writerow([
            timezone.localtime(visit.created_at).strftime("%d/%m/%Y %H:%M:%S"),
            visit.ip_address or "",
            visit.local_ip or "",
            visit.path,
            visit.method,
            visit.status_code,
            visit.user.username if visit.user_id else "Anonyme",
            visit.user_agent,
        ])
    return response


@staff_member_required
@require_http_methods(["GET", "POST"])
def import_visits(request):
    """Importe un journal de visites CSV exporté depuis cette page."""
    if request.method == "GET":
        return render(request, "quiz/import_visits.html")

    upload = request.FILES.get("visits_file")
    if not upload:
        messages.error(request, "Veuillez sélectionner un fichier CSV à importer.")
        return redirect("quiz:import_visits")

    if not upload.name.lower().endswith(".csv"):
        messages.error(request, "Le fichier doit être au format .csv.")
        return redirect("quiz:import_visits")

    try:
        raw = upload.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        messages.error(request, "Fichier illisible : encodage UTF-8 attendu.")
        return redirect("quiz:import_visits")

    reader = csv.DictReader(StringIO(raw))
    headers = set(reader.fieldnames or [])
    required_new = {"Date", "IP publique", "IP locale", "Chemin", "Méthode", "Statut", "Utilisateur", "Navigateur"}
    required_old = {"Date", "IP", "Chemin", "Méthode", "Statut", "Utilisateur", "Navigateur"}
    if not (required_new.issubset(headers) or required_old.issubset(headers)):
        messages.error(
            request,
            "Format CSV invalide. Utilisez un fichier exporté depuis la page Visites.",
        )
        return redirect("quiz:import_visits")

    created = 0
    skipped = 0
    for row in reader:
        path = (row.get("Chemin") or "").strip()
        if not path:
            skipped += 1
            continue
        created_at = timezone.now()
        date_raw = (row.get("Date") or "").strip()
        for fmt in ("%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"):
            try:
                dt = datetime.strptime(date_raw, fmt)
                created_at = timezone.make_aware(dt) if timezone.is_naive(dt) else dt
                break
            except ValueError:
                continue
        method = ((row.get("Méthode") or "GET").strip().upper()[:10]) or "GET"
        try:
            status_code = int((row.get("Statut") or "200").strip())
        except ValueError:
            status_code = 200
        ip_value = (row.get("IP publique") or row.get("IP") or "").strip() or None
        local_ip = (row.get("IP locale") or "").strip() or None
        obj = VisitLog(
            ip_address=ip_value,
            local_ip=local_ip,
            path=path[:500],
            method=method,
            status_code=status_code,
            user=None,
            user_agent=(row.get("Navigateur") or "").strip(),
        )
        obj.save()
        VisitLog.objects.filter(pk=obj.pk).update(created_at=created_at)
        created += 1

    if created:
        messages.success(request, f"{created} visite(s) importée(s)." + (f" {skipped} ligne(s) ignorée(s)." if skipped else ""))
    else:
        messages.warning(request, "Aucune visite importée. Vérifiez le contenu du fichier.")
    return redirect("quiz:visits_dashboard")


@require_POST
def report_local_ip(request):
    """Enregistre l'IP locale détectée côté navigateur (WebRTC, best-effort)."""
    local_ip = ""
    if request.content_type and "application/json" in request.content_type:
        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            payload = {}
        local_ip = str(payload.get("local_ip") or "").strip()
    else:
        local_ip = (request.POST.get("local_ip") or "").strip()

    try:
        ip_obj = ipaddress.ip_address(local_ip)
    except ValueError:
        return JsonResponse({"ok": False, "error": "invalid_ip"}, status=400)

    # On ne garde que les IP privées/locales (le but de WebRTC ici).
    if not (ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local):
        return JsonResponse({"ok": False, "error": "not_private"}, status=400)

    since = timezone.now() - timedelta(minutes=30)
    qs = VisitLog.objects.filter(created_at__gte=since, local_ip__isnull=True)
    user = getattr(request, "user", None)
    if getattr(user, "is_authenticated", False):
        qs = qs.filter(user=user)
    else:
        ip_address = _client_ip(request)
        if ip_address:
            qs = qs.filter(ip_address=ip_address, user__isnull=True)
        else:
            qs = VisitLog.objects.none()

    visit = qs.order_by("-created_at").first()
    if not visit:
        return JsonResponse({"ok": True, "updated": False})

    visit.local_ip = local_ip
    visit.save(update_fields=["local_ip"])
    return JsonResponse({"ok": True, "updated": True})


@staff_member_required
@require_GET
def export_data(request):
    """Exporte les données de la base en JSON (réservé à l'administration)."""
    out = StringIO()
    call_command(
        "dumpdata",
        "--natural-foreign",
        "--natural-primary",
        "--exclude=contenttypes",
        "--exclude=auth.Permission",
        "--exclude=admin.logentry",
        "--exclude=sessions.session",
        "--indent",
        "2",
        stdout=out,
    )
    content = out.getvalue()
    filename = f"backup_quiz_{timezone.now().strftime('%Y%m%d_%H%M%S')}.json"
    response = HttpResponse(content, content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@staff_member_required
@require_http_methods(["GET", "POST"])
def import_data(request):
    """Importe un fichier JSON exporté (réservé à l'administration)."""
    if request.method == "GET":
        return render(request, "quiz/import_data.html")

    upload = request.FILES.get("backup_file")
    if not upload:
        messages.error(request, "Veuillez sélectionner un fichier JSON à importer.")
        return redirect("quiz:import_data")

    if not upload.name.lower().endswith(".json"):
        messages.error(request, "Le fichier doit être au format .json.")
        return redirect("quiz:import_data")

    do_flush = request.POST.get("confirm_flush") == "VIDER"
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile("wb", suffix=".json", delete=False) as tmp:
            for chunk in upload.chunks():
                tmp.write(chunk)
            tmp_path = Path(tmp.name)

        if do_flush:
            call_command("flush", "--noinput")
        call_command("loaddata", str(tmp_path))
    except Exception as exc:
        messages.error(request, f"Import impossible : {exc}")
        return redirect("quiz:import_data")
    finally:
        if tmp_path and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    if do_flush:
        messages.success(
            request,
            "Base vidée puis données importées avec succès. Reconnectez-vous si nécessaire.",
        )
        return redirect("quiz:login")
    messages.success(request, "Données importées avec succès.")
    return redirect("quiz:visits_dashboard")
