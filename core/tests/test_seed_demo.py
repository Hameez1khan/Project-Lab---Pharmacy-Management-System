from django.core.management import call_command
from django.test import TestCase

from core.models import Batch, Product, Sale, User


class SeedDemoTests(TestCase):
    def test_seed_demo_creates_only_synthetic_records_and_is_repeatable(self):
        call_command("seed_demo", username="seed_admin", password="SyntheticDemo921!", with_sales=True)
        self.assertEqual(Product.objects.count(), 12)
        self.assertEqual(Batch.objects.count(), 24)
        self.assertEqual(Sale.objects.count(), 14)
        self.assertTrue(User.objects.get(username="seed_admin").check_password("SyntheticDemo921!"))
        call_command("seed_demo", username="seed_admin", password="ignored", with_sales=True)
        self.assertEqual(Product.objects.count(), 12)
        self.assertEqual(Batch.objects.count(), 24)
        self.assertEqual(Sale.objects.count(), 14)
