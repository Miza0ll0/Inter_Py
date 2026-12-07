from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from quiz.models import VisitLog


class VisitLogMiddlewareTests(TestCase):
    def test_get_request_is_logged_with_ip(self):
        response = self.client.get(
            reverse("quiz:login"),
            HTTP_X_FORWARDED_FOR="203.0.113.10, 10.0.0.1",
            HTTP_USER_AGENT="TestBrowser/1.0",
        )

        self.assertEqual(response.status_code, 200)
        visit = VisitLog.objects.get()
        self.assertEqual(visit.path, reverse("quiz:login"))
        self.assertEqual(visit.method, "GET")
        self.assertEqual(visit.status_code, 200)
        self.assertEqual(visit.ip_address, "203.0.113.10")
        self.assertEqual(visit.user_agent, "TestBrowser/1.0")
        self.assertIsNone(visit.user)

    def test_authenticated_user_is_attached_to_visit(self):
        user = get_user_model().objects.create_user(username="alice", password="pass12345")
        self.client.force_login(user)

        self.client.get(reverse("quiz:index"))

        visit = VisitLog.objects.latest("created_at")
        self.assertEqual(visit.user, user)
        self.assertEqual(visit.path, reverse("quiz:index"))


class VisitsDashboardTests(TestCase):
    def setUp(self):
        self.url = reverse("quiz:visits_dashboard")

    def test_staff_can_see_dashboard(self):
        staff = get_user_model().objects.create_user(
            username="admin", password="pass12345", is_staff=True
        )
        self.client.force_login(staff)
        VisitLog.objects.create(path="/connexion/", ip_address="198.51.100.7", method="GET")

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Suivi des visites")
        self.assertContains(response, "198.51.100.7")
        self.assertContains(response, "/connexion/")

    def test_non_staff_is_redirected(self):
        user = get_user_model().objects.create_user(username="joueur", password="pass12345")
        self.client.force_login(user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)
