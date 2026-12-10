from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from quiz.models import VisitLog


class VisitLogMiddlewareTests(TestCase):
    def test_get_request_is_logged_with_ip(self):
        response = self.client.get(
            reverse("quiz:presentation"),
            HTTP_X_FORWARDED_FOR="203.0.113.10, 10.0.0.1",
            HTTP_USER_AGENT="TestBrowser/1.0",
        )

        self.assertEqual(response.status_code, 200)
        visit = VisitLog.objects.get()
        self.assertEqual(visit.path, reverse("quiz:presentation"))
        self.assertEqual(visit.method, "GET")
        self.assertEqual(visit.status_code, 200)
        self.assertEqual(visit.ip_address, "203.0.113.10")
        self.assertEqual(visit.user_agent, "TestBrowser/1.0")
        self.assertIsNone(visit.user)

    def test_login_page_is_not_logged(self):
        response = self.client.get(reverse("quiz:login"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(VisitLog.objects.count(), 0)

    def test_authenticated_user_is_attached_to_visit(self):
        user = get_user_model().objects.create_user(username="alice", password="pass12345")
        self.client.force_login(user)

        self.client.get(reverse("quiz:index"))

        visit = VisitLog.objects.latest("created_at")
        self.assertEqual(visit.user, user)
        self.assertEqual(visit.path, reverse("quiz:index"))

    def test_navigation_does_not_create_multiple_visits(self):
        self.client.get(
            reverse("quiz:presentation"),
            HTTP_X_FORWARDED_FOR="203.0.113.10",
            HTTP_USER_AGENT="TestBrowser/1.0",
        )
        self.client.get(
            reverse("quiz:signup"),
            HTTP_X_FORWARDED_FOR="203.0.113.10",
            HTTP_USER_AGENT="TestBrowser/1.0",
        )

        self.assertEqual(VisitLog.objects.count(), 1)
        self.assertEqual(VisitLog.objects.get().path, reverse("quiz:presentation"))

    def test_new_visit_after_window(self):
        self.client.get(
            reverse("quiz:presentation"),
            HTTP_X_FORWARDED_FOR="203.0.113.10",
            HTTP_USER_AGENT="TestBrowser/1.0",
        )
        old = VisitLog.objects.get()
        VisitLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timezone.timedelta(minutes=31))

        self.client.get(
            reverse("quiz:signup"),
            HTTP_X_FORWARDED_FOR="203.0.113.10",
            HTTP_USER_AGENT="TestBrowser/1.0",
        )

        self.assertEqual(VisitLog.objects.count(), 2)

    def test_different_ips_are_counted_separately(self):
        self.client.get(reverse("quiz:presentation"), HTTP_X_FORWARDED_FOR="203.0.113.10")
        self.client.get(reverse("quiz:presentation"), HTTP_X_FORWARDED_FOR="203.0.113.11")

        self.assertEqual(VisitLog.objects.count(), 2)


class VisitsDashboardTests(TestCase):
    def setUp(self):
        self.url = reverse("quiz:visits_dashboard")
        self.staff = get_user_model().objects.create_user(
            username="admin", password="pass12345", is_staff=True
        )

    def test_staff_can_see_dashboard(self):
        self.client.force_login(self.staff)
        VisitLog.objects.create(path="/connexion/", ip_address="198.51.100.7", method="GET")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Suivi des visites")
        self.assertContains(response, "198.51.100.7")
        self.assertContains(response, "/connexion/")
        self.assertContains(response, "Exporter les visites (CSV)")
        self.assertContains(response, "Importer des visites")

    def test_non_staff_is_redirected(self):
        user = get_user_model().objects.create_user(username="joueur", password="pass12345")
        self.client.force_login(user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_export_visits_csv(self):
        self.client.force_login(self.staff)
        VisitLog.objects.create(
            path="/presentation/",
            ip_address="203.0.113.9",
            method="GET",
            status_code=200,
            user_agent="TestAgent",
        )

        response = self.client.get(reverse("quiz:export_visits"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        content = response.content.decode("utf-8-sig")
        self.assertIn("Date,IP publique,IP locale,Chemin,Méthode,Statut,Utilisateur,Navigateur", content)
        self.assertIn("203.0.113.9", content)
        self.assertIn("/presentation/", content)

    def test_import_visits_csv(self):
        self.client.force_login(self.staff)
        csv_content = (
            "Date,IP,Chemin,Méthode,Statut,Utilisateur,Navigateur\n"
            "08/12/2026 10:30:00,198.51.100.77,/presentation/,GET,200,Anonyme,TestBrowser\n"
        )
        upload = SimpleUploadedFile("visites.csv", csv_content.encode("utf-8"), content_type="text/csv")

        response = self.client.post(reverse("quiz:import_visits"), {"visits_file": upload}, follow=True)

        self.assertEqual(response.status_code, 200)
        visit = VisitLog.objects.get(ip_address="198.51.100.77", path="/presentation/")
        self.assertEqual(visit.method, "GET")
        self.assertEqual(visit.status_code, 200)
        self.assertEqual(visit.user_agent, "TestBrowser")
        # la date importée doit être conservée
        self.assertEqual(
            timezone.localtime(visit.created_at).strftime("%d/%m/%Y %H:%M:%S"),
            "08/12/2026 10:30:00",
        )

    def test_import_visits_rejects_non_csv(self):
        self.client.force_login(self.staff)
        VisitLog.objects.all().delete()  # ignore les logs éventuels du middleware
        upload = SimpleUploadedFile("visites.txt", b"hello", content_type="text/plain")

        response = self.client.post(reverse("quiz:import_visits"), {"visits_file": upload}, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(VisitLog.objects.filter(path="/presentation/").exists())
        self.assertContains(response, "format .csv")

    def test_clear_visits_requires_confirmation(self):
        self.client.force_login(self.staff)
        VisitLog.objects.create(path="/presentation/", ip_address="203.0.113.1", method="GET")

        response = self.client.post(reverse("quiz:clear_visits"), {"confirm_clear": "NON"}, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(VisitLog.objects.filter(ip_address="203.0.113.1").exists())
        self.assertContains(response, "Confirmation invalide")

    def test_clear_visits_deletes_all(self):
        self.client.force_login(self.staff)
        VisitLog.objects.create(path="/presentation/", ip_address="203.0.113.1", method="GET")
        VisitLog.objects.create(path="/inscription/", ip_address="203.0.113.2", method="GET")

        response = self.client.post(reverse("quiz:clear_visits"), {"confirm_clear": "VIDER"}, follow=True)

        self.assertEqual(response.status_code, 200)
        # Les visites précédentes sont supprimées ; la page de dashboard peut créer une nouvelle visite GET.
        self.assertFalse(VisitLog.objects.filter(ip_address="203.0.113.1").exists())
        self.assertFalse(VisitLog.objects.filter(ip_address="203.0.113.2").exists())
        self.assertContains(response, "Journal des visites réinitialisé")

    def test_report_local_ip_updates_recent_visit(self):
        VisitLog.objects.create(path="/presentation/", ip_address="203.0.113.10", method="GET")

        response = self.client.post(
            reverse("quiz:report_local_ip"),
            data={"local_ip": "10.116.120.79"},
            HTTP_X_FORWARDED_FOR="203.0.113.10",
        )

        self.assertEqual(response.status_code, 200)
        visit = VisitLog.objects.get()
        self.assertEqual(visit.local_ip, "10.116.120.79")

    def test_report_local_ip_rejects_public_ip(self):
        VisitLog.objects.create(path="/presentation/", ip_address="203.0.113.10", method="GET")

        response = self.client.post(
            reverse("quiz:report_local_ip"),
            data={"local_ip": "8.8.8.8"},
            HTTP_X_FORWARDED_FOR="203.0.113.10",
        )

        self.assertEqual(response.status_code, 400)
        visit = VisitLog.objects.get()
        self.assertIsNone(visit.local_ip)
