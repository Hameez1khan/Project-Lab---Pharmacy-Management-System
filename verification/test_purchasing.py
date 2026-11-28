from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from uuid import uuid4
from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from core.models import User, Product, Batch, Supplier, PurchaseOrder, Delivery, AuditEvent
from core.purchasing import save_order, transition_order, receive_delivery, reorder_suggestions
from core.sales import checkout, return_sale


class PurchasingAcceptanceTests(TestCase):
    def setUp(self):
        self.actor=User.objects.create_user("purchasing_verifier",password="Verifier-purchasing!39",role="admin")
        self.product=Product.objects.create(name="Purchasing medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=Decimal("65.25"),min_stock=8)
        self.supplier=Supplier.objects.create(name="Verification Supplier",lead_time_days=2)
        self.today=timezone.localdate()

    def order(self,quantity=10):
        return save_order(self.supplier.pk,self.today,self.today+timedelta(days=2),[{"product_id":self.product.pk,"quantity":quantity}],self.actor,notes="Call on arrival")

    def receipt(self,reference="DELIVERY-01",quantity=4,order=None,cost="65.25",**overrides):
        line={"product_id":self.product.pk,"quantity":quantity,"unit_cost":cost,"batch_number":"VERIFY-LOT",
            "expiry_date":str(self.today+timedelta(days=365))}
        if order:line["order_line_id"]=order.lines.get().pk
        line.update(overrides)
        return receive_delivery(self.supplier.pk,reference,self.today,[line],self.actor,notes="Keep dry",order_id=order.pk if order else None)

    def test_order_lifecycle_stock_only_on_partial_complete_receipt(self):
        order=self.order()
        self.assertEqual(order.lines.get().unit_cost,Decimal("65.25"))
        self.assertEqual(order.total,Decimal("652.50"))
        self.assertEqual(Batch.objects.count(),0)
        transition_order(order.pk,"pending",self.actor)
        transition_order(order.pk,"ordered",self.actor)
        self.receipt(order=order)
        order.refresh_from_db()
        self.assertEqual(order.status,"partially_received")
        self.assertEqual(order.lines.get().outstanding,6)
        self.receipt("DELIVERY-02",6,order)
        order.refresh_from_db()
        self.assertEqual(order.status,"fully_received")
        self.assertEqual(order.lines.get().outstanding,0)
        self.assertEqual(Batch.objects.get().quantity,10)
        self.assertEqual(Delivery.objects.first().notes,"Keep dry")
        with self.assertRaises(ValueError): transition_order(order.pk,"cancelled",self.actor)

    def test_duplicate_reference_case_and_excess_receipt_leave_stock_unchanged(self):
        order=self.order(5); transition_order(order.pk,"pending",self.actor); transition_order(order.pk,"ordered",self.actor)
        with self.assertRaises(ValueError): self.receipt(quantity=6,order=order)
        self.assertEqual(Delivery.objects.count(),0)
        self.receipt(quantity=2,order=order)
        with self.assertRaises(ValueError):self.receipt("delivery-01",quantity=2,order=order)
        self.assertEqual(Batch.objects.get().quantity,2)
        self.assertEqual(Delivery.objects.count(),1)

    def test_direct_receipts_weight_purchase_cost(self):
        self.receipt(quantity=10,cost="40")
        self.receipt("DELIVERY-02",quantity=10,cost="60")
        batch=Batch.objects.get()
        self.assertEqual((batch.quantity,batch.purchase_cost),(20,Decimal("50.00")))
        self.assertIsNone(Delivery.objects.first().order_id)

    def test_one_invalid_delivery_line_rolls_back_everything(self):
        self.receipt(quantity=1)
        valid={"product_id":self.product.pk,"quantity":3,"unit_cost":"50","batch_number":"NEW-LOT","expiry_date":str(self.today+timedelta(days=365))}
        conflict={**valid,"batch_number":"VERIFY-LOT","expiry_date":str(self.today+timedelta(days=366))}
        with self.assertRaises(ValueError):receive_delivery(self.supplier.pk,"BAD-DELIVERY",self.today,[valid,conflict],self.actor)
        self.assertEqual(Delivery.objects.count(),1)
        self.assertEqual(Batch.objects.count(),1)
        self.assertEqual(Batch.objects.get().quantity,1)

    def test_wrong_supplier_and_order_line_rejected(self):
        order=self.order(); transition_order(order.pk,"pending",self.actor); transition_order(order.pk,"ordered",self.actor)
        with self.assertRaises(ValueError):self.receipt(order=order,order_line_id=999999)
        other=Supplier.objects.create(name="Other Verification")
        with self.assertRaises(ValueError):receive_delivery(other.pk,"BAD-SUPPLIER",self.today,[{"product_id":self.product.pk,"quantity":1,"unit_cost":"50"}],self.actor,order_id=order.pk)
        self.assertEqual(Delivery.objects.count(),0)

    def test_order_edit_audit_preserves_old_and_new_line_values(self):
        order=self.order(10)
        save_order(self.supplier.pk,self.today,self.today+timedelta(days=2),
            [{"product_id":self.product.pk,"quantity":5,"unit_cost":"130.50"}],self.actor,order_id=order.pk)
        event=AuditEvent.objects.filter(action="order_saved").latest("pk")
        self.assertIn("lines",event.before)
        self.assertIn("lines",event.after)
        self.assertEqual(event.before["lines"][0]["quantity"],10)
        self.assertEqual(event.after["lines"][0]["quantity"],5)

    def test_order_reference_search_and_admin_permissions(self):
        order=self.order()
        self.client.force_login(self.actor)
        self.assertContains(self.client.get("/purchasing/",{"q":order.reference}),order.reference)
        self.actor.role="pharmacist";self.actor.save()
        for path in ("/purchasing/","/purchasing/orders/new/","/purchasing/receive/","/purchasing/reorder/","/purchasing/suppliers/"):
            self.assertEqual(self.client.get(path).status_code,403)
            self.assertEqual(self.client.post(path,{}).status_code,403)

    def test_pharmacist_forbidden_and_nonfinite_cost_rejected(self):
        self.actor.role="pharmacist"; self.actor.save()
        with self.assertRaises(PermissionError):self.order()
        with self.assertRaises(PermissionError):self.receipt()
        self.actor.role="admin";self.actor.save()
        for value in ("NaN","Infinity","-1","1.001"):
            with self.assertRaises(ValueError):self.receipt(cost=value)
        self.assertEqual(Delivery.objects.count(),0)

    def test_reorder_formula_refunds_expired_stock_outstanding_and_no_history(self):
        Batch.objects.create(product=self.product,batch_number="SALEABLE",expiry_date=self.today+timedelta(days=100),quantity=30,purchase_cost=50)
        Batch.objects.create(product=self.product,batch_number="EXPIRED",expiry_date=self.today-timedelta(days=1),quantity=1000,purchase_cost=50)
        sale=checkout([{"product_id":self.product.pk,"quantity":30}],"cash",self.actor,uuid4())
        return_sale(sale.pk,[{"sale_line_id":sale.lines.get().pk,"quantity":2}],self.actor,uuid4(),"Customer return")
        order=self.order(4);transition_order(order.pk,"pending",self.actor)
        row=reorder_suggestions(30,7,self.supplier.pk)[0]
        self.assertEqual((row["net_units"],row["usable_stock"],row["outstanding"]),(28,2,4))
        self.assertEqual((row["reorder_point"],row["target"],row["suggested"]),(9,37,31))
        transition_order(order.pk,"cancelled",self.actor)
        self.assertEqual(reorder_suggestions(30,7,self.supplier.pk)[0]["suggested"],35)
        fresh=Product.objects.create(name="No history",dosage_form="Tablet",barcode="1234567890124",category="Verification",selling_price=100,purchase_cost=50,min_stock=8)
        for period in (7,30,60,90):
            row=next(row for row in reorder_suggestions(period,7,self.supplier.pk) if row["product"].pk==fresh.pk)
            self.assertEqual(row["suggested"],8)
            self.assertEqual(row["movement"],"no_history")


class ConcurrentReceivingAcceptanceTests(TransactionTestCase):
    def test_duplicate_concurrent_delivery_increases_stock_once(self):
        self.assertNotIn("memory",str(connections["default"].settings_dict["NAME"]))
        actor=User.objects.create_user("receive_verifier",password="Verifier-receive!39",role="admin")
        supplier=Supplier.objects.create(name="Concurrency Supplier")
        product=Product.objects.create(name="Concurrent delivery medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=50)
        barrier=Barrier(2);today=timezone.localdate()
        def receive(_):
            connections.close_all()
            try:
                user=User.objects.get(pk=actor.pk);barrier.wait(timeout=10)
                result=receive_delivery(supplier.pk,"DUPLICATE",today,[{"product_id":product.pk,"quantity":5,"batch_number":"DUP-LOT","expiry_date":str(today+timedelta(days=90)),"unit_cost":"50"}],user)
                return "ok"
            except ValueError:return "rejected"
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(receive,range(2)))
        self.assertEqual(sorted(results),["ok","rejected"])
        self.assertEqual(Delivery.objects.count(),1)
        self.assertEqual(Batch.objects.get().quantity,5)
