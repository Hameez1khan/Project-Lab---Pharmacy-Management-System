import json
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.conf import settings
from django.core.management import call_command
from django.test import TransactionTestCase
from django.utils import timezone
from openpyxl import load_workbook

from core import models
from core.sales import checkout, return_sale
from core.purchasing import save_order, transition_order, receive_delivery
from core.workbook import export_book, import_book, read_book, merge_records, MODELS


class WorkbookAcceptanceTests(TransactionTestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path(settings.BASE_DIR)/".tmp")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"pharmacy.xlsx"
        self.actor = models.User.objects.create_user("source_admin", password="Workbook-only!39", role="admin")
        self.product = models.Product.objects.create(name="Workbook medicine", dosage_form="Tablet", barcode="1234567890123", category="Verification", selling_price=100, purchase_cost=40, prescription_required=True)
        self.today = timezone.localdate()
        self.supplier = models.Supplier.objects.create(name="Verification supplier")
        order = save_order(self.supplier.pk,self.today,self.today+timedelta(days=7),[{"product_id":self.product.pk,"quantity":10,"unit_cost":"40.00"}],self.actor,notes="Order note")
        transition_order(order.pk,"pending",self.actor)
        transition_order(order.pk,"ordered",self.actor)
        receive_delivery(self.supplier.pk,"VERIFY-DELIVERY",self.today,[{"product_id":self.product.pk,"quantity":10,"unit_cost":"40.00","batch_number":"VERIFY","expiry_date":self.today+timedelta(days=60),"order_line_id":order.lines.get().pk}],self.actor,notes="Delivery note",order_id=order.pk)
        sale = checkout([{"product_id":self.product.pk,"quantity":3}],"cash",self.actor,uuid4(),"Synthetic person","123456789")
        return_sale(sale.pk,[{"sale_line_id":sale.lines.get().pk,"quantity":1}],self.actor,uuid4(),"Customer return")

    def export(self):
        export_book(self.path,self.actor)
        return read_book(self.path)

    def empty_target(self):
        call_command("flush",interactive=False,verbosity=0)
        return models.User.objects.create_user("target_admin",password="Target-only!39",role="admin")

    def test_full_round_trip_fresh_target_remaps_relations_without_credentials(self):
        origin, records = self.export()
        expected = {model._meta.model_name:model.objects.count() for model in MODELS}
        target = self.empty_target()
        result = import_book(self.path,target)
        self.assertGreater(result["added"],10)
        for model in MODELS:
            self.assertEqual(model.objects.count(),expected[model._meta.model_name]+(1 if model is models.User else 0),model.__name__)
        imported = models.User.objects.get(username="source_admin")
        self.assertFalse(imported.is_active)
        self.assertFalse(imported.has_usable_password())
        sale = models.Sale.objects.get()
        self.assertEqual(sale.cashier,imported)
        self.assertEqual(sale.total,Decimal("300.00"))
        self.assertEqual(sale.lines.get().prescription.customer_identity,"123456789")
        self.assertEqual(models.Batch.objects.get().quantity,8)
        self.assertEqual(models.SaleReturn.objects.get().total,100)
        self.assertEqual(models.PurchaseOrder.objects.get().status,"fully_received")
        self.assertEqual(models.Delivery.objects.get().notes,"Delivery note")
        again = import_book(self.path,target)
        self.assertEqual(again["added"],0)
        self.assertEqual(again["skipped"],len(records))

    def test_same_origin_skip_then_conflict_rolls_back(self):
        origin, records = self.export()
        self.assertEqual(import_book(self.path,self.actor)["added"],0)
        before = models.TransferMap.objects.count()
        records[("product",self.product.pk)]["selling_price"]="110.00"
        with self.assertRaises(ValueError):merge_records(origin,records,self.actor)
        self.product.refresh_from_db()
        self.assertEqual(self.product.selling_price,100)
        self.assertEqual(models.TransferMap.objects.count(),before)

    def test_tampered_totals_missing_relationship_and_oversold_return_rejected(self):
        origin, records = self.export()
        variants=[]
        broken=deepcopy(records)
        next(v for (label,_),v in broken.items() if label=="sale")["total"]="999.00"
        variants.append(broken)
        broken=deepcopy(records)
        next(v for (label,_),v in broken.items() if label=="batch")["product_id"]=99999
        variants.append(broken)
        broken=deepcopy(records)
        next(v for (label,_),v in broken.items() if label=="returnallocation")["quantity"]=99
        variants.append(broken)
        for broken in variants:
            target=self.empty_target()
            with self.assertRaises(ValueError):merge_records(origin,broken,target)
            self.assertFalse(models.Product.objects.exists())
            self.assertEqual(models.User.objects.count(),1)
            self.assertFalse(models.TransferMap.objects.exists())

    def test_formulas_future_version_and_unknown_fields_are_rejected(self):
        origin, records=self.export()
        book=load_workbook(self.path)
        self.assertEqual(book["_records"].sheet_state,"hidden")
        self.assertEqual(book["Manifest"].sheet_state,"hidden")
        book.worksheets[0]["B2"]="=HYPERLINK(\"https://example.invalid\",\"x\")"
        book.save(self.path);book.close()
        with self.assertRaises(ValueError):read_book(self.path)
        self.export()
        book=load_workbook(self.path);book["Manifest"]["A1"]="Khalis Dawa Web workbook v999";book.save(self.path);book.close()
        with self.assertRaises(ValueError):read_book(self.path)
        records[("user",self.actor.pk)]["is_superuser"]=True
        with self.assertRaises(ValueError):merge_records(origin,records,self.actor)

    def test_export_omits_security_material_and_escapes_business_formula_text(self):
        self.product.name="=1+1";self.product.save()
        _, records=self.export()
        user=records[("user",self.actor.pk)]
        self.assertEqual(set(user),{"username","first_name","last_name","role"})
        self.assertNotIn("password",json.dumps(records[("user",self.actor.pk)]))
        book=load_workbook(self.path,data_only=False)
        self.assertEqual(book.worksheets[0]["B2"].value,"'=1+1")
        self.assertEqual(book.worksheets[0].freeze_panes,"A2")
        self.assertEqual(book.worksheets[0]["A2"].value,1)
        book.close()

    def test_pharmacist_cannot_export_or_merge(self):
        origin,records=self.export()
        pharmacist=models.User.objects.create_user("verification_staff",role="pharmacist")
        with self.assertRaises(PermissionError):export_book(self.path,pharmacist)
        with self.assertRaises(PermissionError):merge_records(origin,records,pharmacist)

    def test_import_enforces_prescription_identity_rules(self):
        origin,records=self.export()
        next(v for (label,_),v in records.items() if label=="prescription")["customer_identity"]="abcdefghi"
        target=self.empty_target()
        with self.assertRaises(ValueError):merge_records(origin,records,target)
        self.assertFalse(models.Product.objects.exists())

    def test_import_rejects_standalone_delivery_linked_to_order_line(self):
        origin,records=self.export()
        next(v for (label,_),v in records.items() if label=="delivery")["order_id"]=None
        target=self.empty_target()
        with self.assertRaises(ValueError):merge_records(origin,records,target)
        self.assertFalse(models.Product.objects.exists())
