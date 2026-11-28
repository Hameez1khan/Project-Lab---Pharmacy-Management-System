from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from core.models import User, Product, Batch, AuditEvent
from core.forms import ProductForm, BatchForm
from core.inventory import adjust_stock, products_with_stock


class InventoryAcceptanceTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("inventory_admin", password="Verify-inventory!42", role="admin")
        self.staff = User.objects.create_user("inventory_staff", password="Verify-inventory!42")
        self.product = Product.objects.create(name="Verification medicine", dosage_form="Tablet",
            barcode="1234567890123", category="Verification", selling_price=Decimal("120.50"),
            purchase_cost=Decimal("80.25"), min_stock=5)
        self.batch = Batch.objects.create(product=self.product, batch_number="VERIFY-01",
            expiry_date=timezone.localdate()+timedelta(days=60), quantity=10, purchase_cost=Decimal("80.25"))

    def test_usable_stock_excludes_expired_and_archived_includes_today(self):
        Batch.objects.create(product=self.product, batch_number="EXPIRED", expiry_date=timezone.localdate()-timedelta(days=1), quantity=50, purchase_cost=1)
        Batch.objects.create(product=self.product, batch_number="ARCHIVED", expiry_date=timezone.localdate()+timedelta(days=1), quantity=60, purchase_cost=1, active=False)
        Batch.objects.create(product=self.product, batch_number="TODAY", expiry_date=timezone.localdate(), quantity=2, purchase_cost=1)
        self.assertEqual(products_with_stock().get(pk=self.product.pk).usable_stock, 12)

    def test_adjustment_keeps_before_after_actor_and_reason(self):
        adjust_stock(self.batch.pk, -3, "Damaged packaging", self.admin)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 7)
        entry = AuditEvent.objects.get(action="stock_adjusted")
        self.assertEqual(entry.before["quantity"], 10)
        self.assertEqual(entry.after["quantity"], 7)
        self.assertEqual(entry.after["reason"], "Damaged packaging")
        self.assertEqual(entry.actor_id, self.admin.pk)

    def test_invalid_adjustments_do_not_change_stock(self):
        for quantity, reason in ((-11,"Damage"),(0,"Correction"),(1,"  "),(1.5,"Correction"),(True,"Correction")):
            with self.subTest(quantity=quantity, reason=reason), self.assertRaises(ValueError):
                adjust_stock(self.batch.pk, quantity, reason, self.admin)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 10)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_pharmacist_cannot_adjust_stock(self):
        with self.assertRaises(PermissionError):
            adjust_stock(self.batch.pk, 1, "Correction", self.staff)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 10)

    def test_audit_failure_rolls_back_adjustment(self):
        with patch("core.inventory.audit", side_effect=RuntimeError("Injected audit failure")):
            with self.assertRaises(RuntimeError):
                adjust_stock(self.batch.pk, -3, "Damage", self.admin)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 10)

    def test_batch_edit_cannot_move_product_or_replace_quantity(self):
        other = Product.objects.create(name="Other verification", dosage_form="Tablet", barcode="1234567890124",
            category="Verification", selling_price=1, purchase_cost=1)
        form = BatchForm(data={"product":other.pk,"batch_number":"VERIFY-01","quantity":999,
            "expiry_date":self.batch.expiry_date.isoformat(),"purchase_cost":"81.25","discount_percent":0}, instance=self.batch)
        self.assertTrue(form.is_valid(), form.errors)
        saved = form.save()
        self.assertEqual(saved.product_id, self.product.pk)
        self.assertEqual(saved.quantity, 10)

    def test_money_rejects_nonfinite_negative_and_excess_precision(self):
        for price in ("NaN", "Infinity", "-0.01", "1.001"):
            form = ProductForm(data={"name":"Bad","dosage_form":"Tablet","barcode":"1234567890125",
                "category":"Verification","selling_price":price,"purchase_cost":"1","min_stock":1})
            self.assertFalse(form.is_valid(), price)
            self.assertIn("selling_price", form.errors)

    def test_duplicate_barcode_and_batch_rejected(self):
        form = ProductForm(data={"name":"Duplicate","dosage_form":"Tablet","barcode":self.product.barcode,
            "category":"Verification","selling_price":"1","purchase_cost":"1","min_stock":1})
        self.assertFalse(form.is_valid())
        form = BatchForm(data={"product":self.product.pk,"batch_number":self.batch.batch_number,
            "expiry_date":self.batch.expiry_date.isoformat(),"quantity":1,"purchase_cost":"1","discount_percent":0})
        self.assertFalse(form.is_valid())

    def test_pharmacist_can_read_but_not_write_inventory_or_audit(self):
        self.client.force_login(self.staff)
        for path in ("/products/", "/batches/"):
            self.assertEqual(self.client.get(path).status_code, 200)
        for path in ("/products/new/", f"/products/{self.product.pk}/edit/", "/batches/new/",
                     f"/batches/{self.batch.pk}/edit/", f"/batches/{self.batch.pk}/adjust/", "/audit/"):
            self.assertEqual(self.client.get(path).status_code, 403, path)
            self.assertEqual(self.client.post(path, {}).status_code, 403, path)

    def test_archive_rejects_stock_and_preserves_records_after_zero_adjustment(self):
        self.client.force_login(self.admin)
        self.client.post(f"/inventory/product/{self.product.pk}/archive/")
        self.product.refresh_from_db()
        self.assertTrue(self.product.active)
        self.client.post(f"/inventory/batch/{self.batch.pk}/archive/")
        self.batch.refresh_from_db()
        self.assertTrue(self.batch.active)
        adjust_stock(self.batch.pk, -10, "Damaged inventory", self.admin)
        self.client.post(f"/inventory/batch/{self.batch.pk}/archive/")
        self.batch.refresh_from_db()
        self.assertFalse(self.batch.active)
        self.assertEqual(Batch.objects.count(), 1)

    def test_product_text_is_escaped_and_category_barcode_filters_work(self):
        self.client.force_login(self.admin)
        self.product.name = '<script>alert("x")</script>'
        self.product.save()
        response = self.client.get("/products/", {"q": self.product.barcode})
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, '<script>alert("x")</script>')
        response = self.client.get("/products/", {"category":"Absent"})
        self.assertNotContains(response, self.product.barcode)
