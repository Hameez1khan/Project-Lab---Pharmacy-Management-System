import uuid
from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from core.models import User, Product, Batch, Sale, Prescription, Allocation
from core.sales import checkout, return_sale

class SalesTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user("cashier",password="Bright!River928")
        self.product=Product.objects.create(name="Medicine",dosage_form="Tablet",barcode="1234567890123",category="Test",selling_price="100",purchase_cost="60")
        self.first=Batch.objects.create(product=self.product,batch_number="EARLY",expiry_date=timezone.localdate()+timedelta(days=10),quantity=2,purchase_cost=60)
        self.second=Batch.objects.create(product=self.product,batch_number="LATER",expiry_date=timezone.localdate()+timedelta(days=30),quantity=5,purchase_cost=60)

    def sale(self,quantity=4,token=None,**kwargs):
        return checkout([{"product_id":self.product.pk,"quantity":quantity}],"cash",self.user,token or uuid.uuid4(),**kwargs)

    def test_fefo_and_idempotency(self):
        token=uuid.uuid4()
        sale=self.sale(token=token)
        self.assertEqual(self.sale(token=token).pk,sale.pk)
        self.assertEqual(list(Allocation.objects.values_list("quantity",flat=True)),[2,2])
        self.assertEqual(sale.total,400)
        self.first.refresh_from_db(); self.second.refresh_from_db()
        self.assertEqual((self.first.quantity,self.second.quantity),(0,3))

    def test_insufficient_and_audit_failure_roll_back(self):
        with self.assertRaises(ValueError):self.sale(8)
        with patch("core.sales.audit",side_effect=RuntimeError("audit failed")):
            with self.assertRaises(RuntimeError):self.sale()
        self.assertEqual(Sale.objects.count(),0)
        self.first.refresh_from_db()
        self.assertEqual(self.first.quantity,2)

    def test_identity_required(self):
        self.product.prescription_required=True; self.product.save()
        with self.assertRaises(ValueError):self.sale(customer_name="Test",customer_identity="bad")
        self.sale(customer_name="Synthetic Customer",customer_identity="123456789")
        self.assertEqual(Prescription.objects.count(),1)

    def test_money_overflow_is_rejected_before_stock_changes(self):
        self.product.selling_price="9999999999.99"
        self.product.save()
        self.first.quantity=100000
        self.first.save()
        with self.assertRaisesRegex(ValueError,"money_limit"):
            self.sale(100000)
        self.assertEqual(Sale.objects.count(),0)
        self.first.refresh_from_db()
        self.assertEqual(self.first.quantity,100000)

    def test_returns_original_batches_and_limit(self):
        sale=self.sale()
        token=uuid.uuid4()
        items=[{"sale_line_id":sale.lines.get().pk,"quantity":3}]
        record=return_sale(sale.pk,items,self.user,token,"Customer return")
        self.assertEqual(return_sale(sale.pk,items,self.user,token,"Customer return").pk,record.pk)
        self.assertEqual(record.total,300)
        self.first.refresh_from_db(); self.second.refresh_from_db()
        self.assertEqual((self.first.quantity,self.second.quantity),(2,4))
        with self.assertRaises(ValueError):return_sale(sale.pk,items,self.user,uuid.uuid4(),"Customer return")

    def test_sale_pages_render_and_http_checkout(self):
        self.client.force_login(self.user)
        self.client.post("/pos/cart/",{"product_id":self.product.pk,"quantity":1,"operation":"add"})
        self.client.get("/pos/")
        token=self.client.session["checkout_token"]
        self.assertEqual(self.client.post("/pos/checkout/",{"token":token,"payment_method":"cash"}).status_code,302)
        for language in ("en","hu","ar"):
            self.client.post("/language/",{"language":language})
            for url in ("/pos/","/sales/","/returns/","/prescriptions/","/sales/1/receipt/","/sales/1/return/"):
                self.assertEqual(self.client.get(url).status_code,200,url)
