from __future__ import annotations

import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.management import call_command
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from .models import VisitLog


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
    latest = list(recent_qs.select_related("user")[:200])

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
