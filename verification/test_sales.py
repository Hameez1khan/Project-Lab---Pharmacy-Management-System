from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4
from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from core.models import User, Product, Batch, Sale, Prescription, SaleReturn, AuditEvent
from core.sales import checkout, return_sale


class SalesAcceptanceTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_user("sales_verifier", password="Verifier-sales!49")
        self.product = Product.objects.create(name="Verification medicine", dosage_form="Tablet", barcode="1234567890123",
            category="Verification", selling_price=Decimal("120.50"), purchase_cost=Decimal("80.25"))
        self.early = Batch.objects.create(product=self.product,batch_number="EARLY",expiry_date=timezone.localdate()+timedelta(days=10),quantity=2,purchase_cost=80)
        self.late = Batch.objects.create(product=self.product,batch_number="LATE",expiry_date=timezone.localdate()+timedelta(days=60),quantity=5,purchase_cost=80)

    def sale(self, quantity=4, token=None, **kwargs):
        return checkout([{"product_id":self.product.pk,"quantity":quantity}],"cash",self.actor,token or uuid4(),**kwargs)

    def test_fefo_price_and_original_batch_partial_refund(self):
        sale = self.sale()
        self.assertEqual(sale.total, Decimal("482.00"))
        self.assertEqual(list(sale.lines.get().allocations.values_list("batch_id","quantity")), [(self.early.pk,2),(self.late.pk,2)])
        self.product.selling_price = 999
        self.product.save()
        record = return_sale(sale.pk,[{"sale_line_id":sale.lines.get().pk,"quantity":3}],self.actor,uuid4(),"Customer return")
        self.assertEqual(record.total, Decimal("361.50"))
        self.early.refresh_from_db(); self.late.refresh_from_db()
        self.assertEqual((self.early.quantity,self.late.quantity),(2,4))

    def test_expired_insufficient_and_failure_after_deduction_roll_back(self):
        Batch.objects.create(product=self.product,batch_number="EXPIRED",expiry_date=timezone.localdate()-timedelta(days=1),quantity=100,purchase_cost=80)
        with self.assertRaises(ValueError): self.sale(8)
        self.assertEqual(Sale.objects.count(),0)
        with patch("core.sales.audit", side_effect=RuntimeError("Injected audit failure")):
            with self.assertRaises(RuntimeError): self.sale(4)
        self.assertEqual(Sale.objects.count(),0)
        self.early.refresh_from_db(); self.late.refresh_from_db()
        self.assertEqual((self.early.quantity,self.late.quantity),(2,5))

    def test_rx_identity_validated_and_preserved_atomically(self):
        self.product.prescription_required=True; self.product.save()
        for identity in ("", "123", "12345678x", "١٢٣٤٥٦٧٨٩"):
            with self.assertRaises(ValueError): self.sale(customer_name="Verification Person",customer_identity=identity)
        self.assertEqual(Sale.objects.count(),0)
        sale=self.sale(customer_name="Verification Person",customer_identity="123456789")
        self.assertEqual(Prescription.objects.get(line__sale=sale).customer_identity,"123456789")
        self.assertFalse(any("123456789" in str(event.after) for event in AuditEvent.objects.all()))

    def test_idempotent_checkout_replay_and_changed_request_rejection(self):
        token=uuid4()
        first=self.sale(2,token)
        self.assertEqual(self.sale(2,token).pk,first.pk)
        with self.assertRaises(ValueError): self.sale(3,token)
        self.assertEqual(Sale.objects.count(),1)
        self.early.refresh_from_db(); self.late.refresh_from_db()
        self.assertEqual(self.early.quantity+self.late.quantity,5)

    def test_duplicate_cart_lines_aggregate_before_allocating(self):
        sale=checkout([{"product_id":self.product.pk,"quantity":2}]*2,"cash",self.actor,uuid4())
        self.assertEqual(sale.lines.count(),1)
        self.assertEqual(sale.lines.get().quantity,4)

    def test_pos_card_shows_the_same_discounted_price_as_checkout(self):
        self.early.discount_percent=10; self.early.save()
        self.client.force_login(self.actor)
        response=self.client.get("/pos/", {"q":self.product.barcode})
        self.assertContains(response,"108.45")
        sale=self.sale(1)
        self.assertEqual(sale.total,Decimal("108.45"))

    def test_sale_total_cannot_exceed_database_money_precision(self):
        self.product.selling_price=Decimal("9999999999.99"); self.product.save()
        self.early.quantity=100000; self.early.save()
        try:
            sale=self.sale(100000)
        except ValueError:
            self.assertEqual(Sale.objects.count(),0)
            self.early.refresh_from_db(); self.assertEqual(self.early.quantity,100000)
        else:
            persisted=Sale.objects.get(pk=sale.pk)
            self.assertEqual(persisted.total,Decimal("999999999999000.00"))

    def test_return_replay_excess_window_and_expired_original_batch(self):
        sale=self.sale(2)
        token=uuid4(); lines=[{"sale_line_id":sale.lines.get().pk,"quantity":1}]
        first=return_sale(sale.pk,lines,self.actor,token,"Customer return")
        self.assertEqual(return_sale(sale.pk,lines,self.actor,token,"Customer return").pk,first.pk)
        with self.assertRaises(ValueError):
            return_sale(sale.pk,[{"sale_line_id":sale.lines.get().pk,"quantity":2}],self.actor,uuid4(),"Customer return")
        self.early.expiry_date=timezone.localdate()-timedelta(days=1); self.early.save()
        with self.assertRaises(ValueError): return_sale(sale.pk,lines,self.actor,uuid4(),"Customer return")
        Sale.objects.filter(pk=sale.pk).update(created_at=timezone.now()-timedelta(days=4))
        with self.assertRaises(ValueError): return_sale(sale.pk,lines,self.actor,uuid4(),"Customer return")
        self.assertEqual(SaleReturn.objects.count(),1)


class ConcurrentSalesAcceptanceTests(TransactionTestCase):
    def setUp(self):
        self.actor=User.objects.create_user("concurrent_staff",password="Verifier-sales!49")
        self.product=Product.objects.create(name="Concurrent medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=50)
        self.batch=Batch.objects.create(product=self.product,batch_number="CONCURRENT",expiry_date=timezone.localdate()+timedelta(days=20),quantity=5,purchase_cost=50)

    def race(self, action):
        self.assertNotIn("memory",str(connections["default"].settings_dict["NAME"]),"Run with --settings=verification.file_settings")
        barrier=Barrier(2)
        def task(index):
            connections.close_all()
            try:
                actor=User.objects.get(pk=self.actor.pk)
                barrier.wait(timeout=10)
                return ("ok",action(index,actor).pk)
            except ValueError as error:
                return ("rejected",str(error))
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(task,range(2)))

    def test_concurrent_sales_cannot_oversell(self):
        results=self.race(lambda index,actor: checkout([{"product_id":self.product.pk,"quantity":4}],"cash",actor,uuid4()))
        self.assertEqual(sorted(result[0] for result in results),["ok","rejected"])
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity,1)
        self.assertEqual(Sale.objects.count(),1)

    def test_concurrent_duplicate_checkout_executes_once(self):
        token=uuid4()
        results=self.race(lambda index,actor: checkout([{"product_id":self.product.pk,"quantity":4}],"cash",actor,token))
        self.assertEqual(results[0],results[1])
        self.assertEqual(Sale.objects.count(),1)
        self.batch.refresh_from_db(); self.assertEqual(self.batch.quantity,1)

    def test_concurrent_returns_cannot_double_refund(self):
        sale=checkout([{"product_id":self.product.pk,"quantity":4}],"cash",self.actor,uuid4())
        line_id=sale.lines.get().pk
        results=self.race(lambda index,actor: return_sale(sale.pk,[{"sale_line_id":line_id,"quantity":3}],actor,uuid4(),"Customer return"))
        self.assertEqual(sorted(result[0] for result in results),["ok","rejected"])
        self.batch.refresh_from_db(); self.assertEqual(self.batch.quantity,4)
        self.assertEqual(SaleReturn.objects.count(),1)
