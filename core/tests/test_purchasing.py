from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from core.models import User,Product,Supplier,Batch,Delivery
from core.purchasing import save_order,transition_order,receive_delivery,reorder_suggestions

class PurchasingTests(TestCase):
    def setUp(self):
        self.admin=User.objects.create_user("manager",password="Bright!River928",role="admin")
        self.product=Product.objects.create(name="Medicine",dosage_form="Tablet",barcode="1234567890123",category="Test",selling_price=100,purchase_cost=60,min_stock=10)
        self.supplier=Supplier.objects.create(name="Test Supplier",lead_time_days=3)
        self.today=timezone.localdate()

    def order(self):
        return save_order(self.supplier.pk,self.today,self.today+timedelta(days=3),[{"product_id":self.product.pk,"quantity":10}],self.admin,"Keep cool")

    def receive(self,order,quantity,reference):
        return receive_delivery(self.supplier.pk,reference,self.today,[{"product_id":self.product.pk,"quantity":quantity,"unit_cost":60,"batch_number":"B1","expiry_date":self.today+timedelta(days=100),"order_line_id":order.lines.get().pk}],self.admin,notes="Delivered intact",order_id=order.pk)

    def test_order_partial_complete_and_duplicate(self):
        order=self.order()
        self.assertEqual(order.total,600)
        transition_order(order.pk,"pending",self.admin);transition_order(order.pk,"ordered",self.admin)
        self.receive(order,4,"REF1");order.refresh_from_db()
        self.assertEqual(order.status,"partially_received")
        self.receive(order,6,"REF2");order.refresh_from_db()
        self.assertEqual(order.status,"fully_received")
        self.assertEqual(Batch.objects.get().quantity,10)
        with self.assertRaises(ValueError):self.receive(order,6,"REF2")
        self.assertEqual(Delivery.objects.count(),2)

    def test_reorder_counts_outstanding_not_draft(self):
        order=self.order()
        self.assertEqual(reorder_suggestions()[0]["suggested"],10)
        transition_order(order.pk,"pending",self.admin)
        self.assertEqual(reorder_suggestions()[0]["suggested"],0)
        transition_order(order.pk,"cancelled",self.admin)
        self.assertEqual(reorder_suggestions()[0]["suggested"],10)

    def test_localized_pages_and_notes(self):
        self.client.force_login(self.admin)
        order=self.order()
        for language in ("en","hu","ar"):
            self.client.post("/language/",{"language":language})
            for url in ("/purchasing/","/purchasing/orders/new/",f"/purchasing/orders/{order.pk}/","/purchasing/suppliers/","/purchasing/suppliers/new/","/purchasing/receive/","/purchasing/reorder/","/purchasing/deliveries/"):
                self.assertEqual(self.client.get(url).status_code,200,url)
        self.assertContains(self.client.get(f"/purchasing/orders/{order.pk}/"),"Keep cool")
