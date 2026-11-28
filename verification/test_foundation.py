"""Independent tests; only run with this repository's Django settings."""
from django.test import Client, TestCase
from core.models import User, AuditEvent


class FoundationAcceptanceTests(TestCase):
    password = "Verification-only!39z"

    def setUp(self):
        self.admin = User.objects.create_user("verification_admin", password=self.password, role="admin")
        self.pharmacist = User.objects.create_user("verification_staff", password=self.password)

    def test_anonymous_and_pharmacist_cannot_manage_users(self):
        self.assertEqual(self.client.get("/users/").status_code, 302)
        self.client.force_login(self.pharmacist)
        self.assertEqual(self.client.get("/users/").status_code, 403)
        response = self.client.post("/users/", {"username": "forged_admin", "role": "admin",
            "password1": self.password, "password2": self.password})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(User.objects.filter(username="forged_admin").exists())

    def test_authenticated_identity_not_taken_from_input(self):
        self.client.force_login(self.pharmacist)
        response = self.client.get("/api/session/?role=admin&username=verification_admin")
        self.assertEqual(response.json()["role"], "pharmacist")
        self.assertEqual(response.json()["username"], self.pharmacist.username)

    def test_cookie_mutations_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        for url in ("/login/", "/language/", "/logout/"):
            self.assertEqual(client.post(url, {}).status_code, 403, url)
        client.force_login(self.admin)
        for url in ("/users/", "/settings/"):
            self.assertEqual(client.post(url, {}).status_code, 403, url)

    def test_logout_invalidates_session_and_is_post_only(self):
        self.client.force_login(self.admin)
        old_session = self.client.cookies["sessionid"].value
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertEqual(self.client.post("/logout/").status_code, 302)
        replay = Client()
        replay.cookies["sessionid"] = old_session
        self.assertEqual(replay.get("/api/session/").status_code, 302)

    def test_password_change_rejects_old_password_and_other_sessions(self):
        self.client.force_login(self.admin)
        other = Client()
        other.force_login(self.admin)
        new = "Another-verified!29Z"
        self.assertEqual(self.client.post("/settings/", {"old_password": self.password,
            "new_password1": new, "new_password2": new}).status_code, 302)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(new))
        self.assertFalse(self.admin.check_password(self.password))
        self.assertEqual(other.get("/api/session/").status_code, 302)
        self.assertEqual(self.client.get("/api/session/").status_code, 200)

    def test_disabled_user_loses_existing_session(self):
        self.client.force_login(self.pharmacist)
        self.pharmacist.is_active = False
        self.pharmacist.save()
        self.assertEqual(self.client.get("/api/session/").status_code, 302)

    def test_throttle_and_generic_invalid_login(self):
        for _ in range(5):
            response = self.client.post("/login/", {"username": self.admin.username, "password": "invalid"})
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(b"Traceback", response.content)
        self.assertEqual(self.client.post("/login/", {
            "username": self.admin.username, "password": self.password}).status_code, 429)

    def test_role_rechecked_after_demotion(self):
        self.client.force_login(self.admin)
        self.admin.role = "pharmacist"
        self.admin.save()
        self.assertEqual(self.client.get("/users/").status_code, 403)

    def test_admin_creation_hashes_password_and_records_actor(self):
        self.client.force_login(self.admin)
        response = self.client.post("/users/", {"username": "new_staff", "role": "pharmacist",
            "password1": self.password, "password2": self.password, "actor": self.pharmacist.pk})
        self.assertEqual(response.status_code, 302)
        new = User.objects.get(username="new_staff")
        self.assertNotEqual(new.password, self.password)
        self.assertTrue(new.check_password(self.password))
        self.assertEqual(AuditEvent.objects.get(action="user_created").actor_id, self.admin.pk)

    def test_redirect_rejects_external_and_backslash_urls(self):
        for destination in ("https://example.org", "//example.org", "/\\example.org"):
            response = self.client.post("/language/", {"language": "hu", "next": destination})
            self.assertEqual(response.url, "/")

    def test_locale_changes_document_direction(self):
        for language, direction in (("en", "ltr"), ("hu", "ltr"), ("ar", "rtl")):
            self.client.post("/language/", {"language": language, "next": "/login/"})
            response = self.client.get("/login/")
            self.assertContains(response, f'lang="{language}"')
            self.assertContains(response, f'dir="{direction}"')
            self.assertContains(response, "Khalis Dawa")

    def test_security_headers(self):
        response = self.client.get("/login/")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
