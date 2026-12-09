import uuid
from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase
from django.utils import timezone
from core.models import User, Product, Batch, Sale, Prescription, Allocation
from core.sales import checkout, return_sale

class SalesTests(TestCase):
    def test_delete_restores_stock_and_blocks_refunded_sales(self):
        self.user.role='admin'
        self.user.save()
        self.client.force_login(self.user)
        sale=self.sale()
        response=self.client.post(f'/sales/{sale.pk}/delete/')
        self.assertEqual(response.status_code,302)
        self.assertFalse(Sale.objects.filter(pk=sale.pk).exists())
        self.first.refresh_from_db()
        self.second.refresh_from_db()
        self.assertEqual((self.first.quantity,self.second.quantity),(2,5))
        sale=self.sale()
        return_sale(sale.pk,[{'sale_line_id':sale.lines.get().pk,'quantity':1}],self.user,uuid.uuid4(),'Unopened return')
        self.client.post(f'/sales/{sale.pk}/delete/')
        self.assertTrue(Sale.objects.filter(pk=sale.pk).exists())

    def test_expiry_discount_boundaries(self):
        from core.sales import price_for
        self.product.refresh_from_db()
        today=timezone.localdate()
        for days, quantity, active, expected in [(0,2,True,90),(30,2,True,90),(31,2,True,100),(-1,2,True,100),(10,0,True,100),(10,2,False,100)]:
            self.first.expiry_date=today+timedelta(days=days)
            self.first.quantity=quantity
            self.first.active=active
            self.assertEqual(price_for(self.product,[self.first]),expected)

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
        self.assertEqual(sale.total,360)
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
        self.assertEqual(record.total,270)
        self.first.refresh_from_db(); self.second.refresh_from_db()
        self.assertEqual((self.first.quantity,self.second.quantity),(2,4))
        with self.assertRaises(ValueError):return_sale(sale.pk,items,self.user,uuid.uuid4(),"Customer return")

    def test_sale_pages_render_and_http_checkout(self):
        self.client.force_login(self.user)
        self.client.post("/pos/cart/",{"product_id":self.product.pk,"quantity":1,"operation":"add"})
        self.client.get("/pos/")
        token=self.client.session["checkout_token"]
        response=self.client.post("/pos/checkout/",{"token":token,"payment_method":"cash"})
        self.assertRedirects(response,'/pos/',fetch_redirect_response=False)
        self.assertEqual(self.client.session['cart'],{})
        response=self.client.get('/pos/')
        self.assertContains(response,'Sale completed')
        self.assertContains(response,'View receipt')
        self.assertNotContains(self.client.get('/pos/'),'Sale completed')
        for language in ("en","hu","ar"):
            self.client.post("/language/",{"language":language})
            for url in ("/pos/","/sales/","/returns/","/prescriptions/","/sales/1/receipt/","/sales/1/return/"):
                self.assertEqual(self.client.get(url).status_code,200,url)
