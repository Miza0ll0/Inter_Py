from __future__ import annotations

from datetime import timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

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
