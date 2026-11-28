from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from core.models import User, Product, Batch, AuditEvent
from core.inventory import adjust_stock, products_with_stock

class InventoryTests(TestCase):
    def setUp(self):
        self.admin=User.objects.create_user("manager",password="Bright!River928",role="admin")
        self.staff=User.objects.create_user("staff",password="Bright!River928")
        self.product=Product.objects.create(name="Test medicine",dosage_form="Tablet",barcode="1234567890123",category="Test",selling_price=Decimal("125.50"),purchase_cost=Decimal("80.25"))
        self.batch=Batch.objects.create(product=self.product,batch_number="LOT1",expiry_date=timezone.localdate()+timedelta(days=30),quantity=10,purchase_cost=80)

    def test_usable_stock_excludes_expired(self):
        Batch.objects.create(product=self.product,batch_number="EXPIRED",expiry_date=timezone.localdate()-timedelta(days=1),quantity=99,purchase_cost=80)
        self.assertEqual(products_with_stock().get(pk=self.product.pk).usable_stock,10)

    def test_adjustment_and_audit(self):
        adjust_stock(self.batch.pk,-3,"Damaged packaging",self.admin)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity,7)
        event=AuditEvent.objects.get(action="stock_adjusted")
        self.assertEqual(event.before["quantity"],10)
        self.assertEqual(event.after["quantity"],7)
        with self.assertRaises(ValueError):
            adjust_stock(self.batch.pk,-8,"Count correction",self.admin)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity,7)

    def test_inventory_permissions_and_all_locales_render(self):
        self.client.force_login(self.staff)
        for url in ("/products/new/","/batches/new/",f"/batches/{self.batch.pk}/adjust/","/audit/"):
            self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.admin)
        for language in ("en","hu","ar"):
            self.client.post("/language/",{"language":language})
            for url in ("/products/","/batches/","/products/new/","/batches/new/","/audit/"):
                self.assertEqual(self.client.get(url).status_code,200)

    def test_archiving_cannot_hide_stock(self):
        self.client.force_login(self.admin)
        self.client.post(f"/inventory/product/{self.product.pk}/archive/")
        self.product.refresh_from_db()
        self.assertTrue(self.product.active)
        adjust_stock(self.batch.pk,-10,"Stock correction",self.admin)
        self.client.post(f"/inventory/product/{self.product.pk}/archive/")
        self.product.refresh_from_db()
        self.assertFalse(self.product.active)

    def test_product_validation_and_duplicate(self):
        self.client.force_login(self.admin)
        payload={"name":"Other", "dosage_form":"Capsule", "barcode":"1234567890123", "category":"Test", "selling_price":"10", "purchase_cost":"5", "min_stock":"2"}
        response=self.client.post("/products/new/",payload)
        self.assertEqual(response.status_code,200)
        self.assertEqual(Product.objects.count(),1)
        payload["barcode"]="2222222222222"
        self.assertEqual(self.client.post("/products/new/",payload).status_code,302)
        payload["barcode"]="3333333333333"
        payload["selling_price"]="-1"
        self.assertEqual(self.client.post("/products/new/",payload).status_code,200)
        self.assertEqual(Product.objects.count(),2)

    def test_batch_edit_cannot_override_stock_or_product(self):
        self.client.force_login(self.admin)
        response=self.client.post(f"/batches/{self.batch.pk}/edit/",{"product":self.product.pk,"batch_number":"LOT1", "expiry_date":self.batch.expiry_date.isoformat(),"quantity":999,"purchase_cost":"80","discount_percent":0})
        self.assertEqual(response.status_code,302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity,10)
