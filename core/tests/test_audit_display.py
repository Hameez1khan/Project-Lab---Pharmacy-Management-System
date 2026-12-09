from django.test import TestCase
from core.models import User, AuditEvent


class AuditDisplayTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username='manager', role='admin')
        self.client.force_login(self.admin)
        AuditEvent.objects.create(actor=self.admin, action='sale_stock', entity='batch', entity_id='3',
            before={'batch_number': 'AMX-26B', 'quantity': 196},
            after={'batch_number': 'AMX-26B', 'quantity': 192, 'reason': 'Sale 12'})

    def test_readable_stock_changes_and_search(self):
        for query in ['', 'AMX-26B', 'manager', 'Administrator']:
            response = self.client.get('/audit/', {'q': query})
            self.assertContains(response, 'AMX-26B')
            self.assertContains(response, '196 → 192 units')
            self.assertNotContains(response, '<pre>')
        self.assertNotContains(self.client.get('/audit/', {'q': 'not-found'}), 'AMX-26B')

    def test_languages_and_unknown_event(self):
        AuditEvent.objects.create(action='imported_action', entity='product', entity_id='9')
        for language in ['en', 'hu', 'ar']:
            self.client.post('/language/', {'language': language})
            self.assertEqual(self.client.get('/audit/').status_code, 200)

    def test_pharmacist_cannot_access(self):
        self.client.force_login(User.objects.create_user(username='staff'))
        self.assertEqual(self.client.get('/audit/').status_code, 403)
