from django.test import TestCase, Client
from core.models import User, AuditEvent
from core.i18n import CATALOG

class AuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(username="manager", password="River!Green4729", role="admin")
        cls.staff = User.objects.create_user(username="pharmacist", password="River!Green4729")

    def test_login_logout_and_backend_permissions(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.client.login(username="pharmacist", password="River!Green4729")
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/users/").status_code, 403)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_csrf_is_required_for_login(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post("/login/", {"username":"manager", "password":"River!Green4729"}).status_code, 403)
        client.get("/login/")
        response = client.post("/login/", {"username":"manager", "password":"River!Green4729"},
                               HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
        self.assertEqual(response.status_code, 302)

    def test_login_throttled(self):
        for _ in range(5):
            self.assertEqual(self.client.post("/login/", {"username":"manager", "password":"wrong"}).status_code, 200)
        self.assertEqual(self.client.post("/login/", {"username":"manager", "password":"wrong"}).status_code, 429)

    def test_password_change_and_session_invalidation(self):
        other = Client()
        other.login(username="manager", password="River!Green4729")
        self.client.login(username="manager", password="River!Green4729")
        response = self.client.post("/settings/", {"old_password":"River!Green4729",
            "new_password1":"Coast!Blue8921", "new_password2":"Coast!Blue8921"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(other.get("/").status_code, 302)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.check_password("River!Green4729"))
        self.assertTrue(self.admin.check_password("Coast!Blue8921"))
        self.assertNotIn("Coast", str(list(AuditEvent.objects.values())))

    def test_admin_user_creation_ignores_privileged_flags(self):
        self.client.force_login(self.admin)
        response = self.client.post("/users/", {"username":"newstaff", "role":"pharmacist", "is_superuser":"true",
            "password1":"Bright!House9723", "password2":"Bright!House9723"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.get(username="newstaff").is_superuser)

    def test_languages_and_redirects(self):
        for language in ("en", "hu", "ar"):
            self.client.post("/language/", {"language":language})
            response = self.client.get("/login/")
            self.assertContains(response, 'lang="'+language+'"')
            self.assertContains(response, 'dir="'+("rtl" if language == "ar" else "ltr")+'"')
        self.assertEqual(self.client.post("/language/", {"language":"xx"}).status_code, 400)
        self.assertEqual(self.client.post("/language/", {"language":"en", "next":"//evil.example"})["Location"], "/")
        self.assertTrue(all(len(value) == 3 and all(value) for value in CATALOG.values()))
