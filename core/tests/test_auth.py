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

    def test_settings_admin_changes_selected_user(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get('/settings/'), 'id_target_user')
        other = Client()
        other.force_login(self.staff)
        data = {'target_user': self.staff.pk, 'old_password': 'wrong',
                'new_password1': 'Forest!Light398', 'new_password2': 'Forest!Light398'}
        self.assertEqual(self.client.post('/settings/', data).status_code, 200)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password('River!Green4729'))
        data['old_password'] = 'River!Green4729'
        self.assertEqual(self.client.post('/settings/', data).status_code, 302)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password('Forest!Light398'))
        self.assertEqual(other.get('/').status_code, 302)
        self.assertEqual(self.client.get('/settings/').status_code, 200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password('River!Green4729'))
        event = AuditEvent.objects.get(action='user_password_reset')
        self.assertEqual(event.actor_id, self.admin.pk)
        self.assertEqual(event.entity_id, str(self.staff.pk))

    def test_settings_staff_cannot_target_another_account(self):
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get('/settings/'), 'id_target_user')
        self.client.post('/settings/', {'target_user': self.admin.pk,
            'old_password': 'River!Green4729', 'new_password1': 'Forest!Light398',
            'new_password2': 'Forest!Light398'})
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password('River!Green4729'))

    def test_settings_invalid_target_and_mismatch(self):
        self.client.force_login(self.admin)
        for target, confirmation in [('999999', 'Forest!Light398'), (self.staff.pk, 'Mismatch!1234')]:
            response = self.client.post('/settings/', {'target_user': target,
                'old_password': 'River!Green4729', 'new_password1': 'Forest!Light398',
                'new_password2': confirmation})
            self.assertEqual(response.status_code, 200)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password('River!Green4729'))

    def test_common_password_shows_specific_error(self):
        self.client.force_login(self.admin)
        response = self.client.post('/settings/', {'target_user': self.staff.pk,
            'old_password': 'River!Green4729', 'new_password1': 'abcde12345',
            'new_password2': 'abcde12345'})
        self.assertContains(response, 'This password is too common.')
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password('River!Green4729'))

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

    def test_admin_can_manage_team_but_cannot_remove_last_active_admin(self):
        self.client.force_login(self.admin)
        other = User.objects.create_user("otheradmin", password="River!Green4729", role="admin")
        response = self.client.post(f"/users/{other.pk}/edit/", {"role": "pharmacist", "is_active": "on"})
        self.assertEqual(response.status_code, 302)
        other.refresh_from_db()
        self.assertEqual(other.role, "pharmacist")
        response = self.client.post(f"/users/{self.admin.pk}/edit/", {"role": "pharmacist", "is_active": "on"})
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f"/users/{self.staff.pk}/edit/", {"role": "pharmacist", "is_active": ""})
        self.assertEqual(response.status_code, 302)
        self.staff.refresh_from_db()
        self.assertFalse(self.staff.is_active)
        self.assertTrue(AuditEvent.objects.filter(action="user_updated", entity_id=str(self.staff.pk)).exists())

    def test_admin_can_reset_staff_password_without_storing_it_in_audit(self):
        self.client.force_login(self.admin)
        response = self.client.post(f"/users/{self.staff.pk}/password/", {
            "new_password1": "Forest!Light398", "new_password2": "Forest!Light398",
        })
        self.assertEqual(response.status_code, 302)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password("Forest!Light398"))
        event = AuditEvent.objects.get(action="user_password_reset", entity_id=str(self.staff.pk))
        self.assertNotIn("Forest", str(event.after))

    def test_languages_and_redirects(self):
        for language in ("en", "hu", "ar"):
            self.client.post("/language/", {"language":language})
            response = self.client.get("/login/")
            self.assertContains(response, 'lang="'+language+'"')
            self.assertContains(response, 'dir="'+("rtl" if language == "ar" else "ltr")+'"')
        self.assertEqual(self.client.post("/language/", {"language":"xx"}).status_code, 400)
        self.assertEqual(self.client.post("/language/", {"language":"en", "next":"//evil.example"})["Location"], "/")
        self.assertTrue(all(len(value) == 3 and all(value) for value in CATALOG.values()))
