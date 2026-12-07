from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class PublicPresentationTests(TestCase):
    """La page de présentation est la porte d'entrée publique du site."""

    def setUp(self):
        self.url = reverse("quiz:presentation")

    def test_presentation_is_public_and_indexable(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Quiz interactif")
        self.assertContains(response, "Créer un compte gratuit")
        self.assertContains(
            response, '<meta name="robots" content="index, follow">'
        )
        self.assertContains(
            response,
            f'<link rel="canonical" href="http://testserver{self.url}">',
        )
        self.assertContains(response, reverse("quiz:login"))
        self.assertContains(response, reverse("quiz:signup"))

    def test_presentation_describes_the_main_features(self):
        response = self.client.get(self.url)

        self.assertContains(response, "Mode solo")
        self.assertContains(response, "Duel local")
        self.assertContains(response, "Duel en ligne")
        self.assertContains(response, "Assistant IA")
        self.assertContains(response, "Questions fréquentes")

    def test_presentation_offers_an_interactive_demo(self):
        response = self.client.get(self.url)

        self.assertContains(response, "data-demo-quiz")
        self.assertContains(response, "Trois questions, correction immédiate")
        self.assertContains(response, "data-demo-option")
        self.assertContains(response, "Canberra")

    def test_authenticated_visitor_gets_the_dashboard_call_to_action(self):
        user = get_user_model().objects.create_user(
            username="joueur", password="pass12345"
        )
        self.client.force_login(user)

        response = self.client.get(self.url)

        self.assertContains(response, "Ouvrir mon tableau de bord")
        self.assertContains(response, reverse("quiz:index"))

    def test_canonical_and_og_url_ignore_query_strings(self):
        response = self.client.get(self.url, {"utm_source": "google"})

        self.assertContains(
            response,
            f'<link rel="canonical" href="http://testserver{self.url}">',
        )
        self.assertContains(
            response,
            f'<meta property="og:url" content="http://testserver{self.url}">',
        )
        self.assertNotContains(response, "utm_source")


class AccountPageSeoTests(TestCase):
    def test_login_and_signup_pages_are_indexable(self):
        for name, path in (("login", "/connexion/"), ("signup", "/inscription/")):
            with self.subTest(page=name):
                response = self.client.get(reverse(f"quiz:{name}"))

                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response, '<meta name="robots" content="index, follow">'
                )
                self.assertContains(
                    response,
                    f'<link rel="canonical" href="http://testserver{path}">',
                )

    def test_private_dashboard_stays_noindex(self):
        user = get_user_model().objects.create_user(
            username="joueur", password="pass12345"
        )
        self.client.force_login(user)

        response = self.client.get(reverse("quiz:index"))

        self.assertContains(
            response, '<meta name="robots" content="noindex, nofollow">'
        )


class RobotsAndSitemapTests(TestCase):
    def test_robots_txt_allows_public_pages_and_blocks_private_areas(self):
        response = self.client.get(reverse("robots_txt"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("text/plain", response["Content-Type"])
        content = response.content.decode()
        self.assertIn("Allow: /presentation/", content)
        self.assertIn("Allow: /connexion/", content)
        self.assertIn("Allow: /inscription/", content)
        for path in ("/admin/", "/incognito/", "/duel/", "/ai/", "/round/", "/start/"):
            self.assertIn(f"Disallow: {path}", content)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", content)

    def test_sitemap_xml_lists_only_public_pages(self):
        response = self.client.get(reverse("sitemap_xml"))

        self.assertEqual(response.status_code, 200)
        self.assertIn("application/xml", response["Content-Type"])
        content = response.content.decode()
        self.assertEqual(content.count("<url>"), 3)
        public_paths = (
            reverse("quiz:presentation"),
            reverse("quiz:login"),
            reverse("quiz:signup"),
        )
        for path in public_paths:
            self.assertIn(f"<loc>http://testserver{path}</loc>", content)
        for private_path in ("/admin/", "/ai/", "/duel/", "/incognito/"):
            self.assertNotIn(f"<loc>http://testserver{private_path}", content)
