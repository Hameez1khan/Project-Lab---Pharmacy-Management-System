from pathlib import Path
from tempfile import TemporaryDirectory
from django.conf import settings
from django.test import TestCase
from openpyxl import Workbook
from core.models import User,Product,Batch
from core.desktop_import import desktop_inventory
from core.workbook import import_book


class DesktopInventoryAcceptanceTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(dir=Path(settings.BASE_DIR)/".tmp")
        self.addCleanup(self.temp.cleanup)
        self.actor=User.objects.create_user("desktop_import_admin",role="admin")

    def fixture(self,version):
        path=Path(self.temp.name)/f"desktop-v{version}.xlsx"
        book=Workbook();book.active.title="Overview"
        manifest=book.create_sheet("Manifest")
        manifest.append([f"Pharmacy workbook v{version}","synthetic-origin",None])
        for table,count in (("products",1),("batches",1),("users",2),("sales",3)):
            manifest.append([table,count,count])
        prefix="" if version==1 else "_data_"
        products=book.create_sheet(prefix+"products")
        products.append(["id","name","dosage_form","barcode","selling_price","purchase_cost","min_stock_level","category","manufacturer","prescription_required"])
        products.append([4,"''Imported medicine","''Tablet","''1234567890123",100,40,10,"''Verification","''Manufacturer",1])
        batches=book.create_sheet(prefix+"batches")
        batches.append(["id","product_id","batch_number","expiry_date","quantity","purchase_unit_cost","discount_percent"])
        batches.append([7,4,"''IMPORT-7","''2028-12-31",20,40,5])
        book.save(path);book.close()
        return path

    def test_explicit_inventory_mode_all_versions_and_exclusion_notice(self):
        for version in (1,2,3,4):
            with self.subTest(version=version):
                path=self.fixture(version)
                with self.assertRaises(ValueError):import_book(path,self.actor)
                result=desktop_inventory(path,self.actor)
                self.assertTrue(result["inventory_only"])
                self.assertEqual(result["excluded_records"],5)
                self.assertEqual(Product.objects.count(),1)
                self.assertEqual(Batch.objects.count(),1)
                self.assertEqual(User.objects.count(),1)
                self.assertEqual(Product.objects.get().purchase_cost,40)
                self.assertEqual(Batch.objects.get().product,Product.objects.get())
                self.assertEqual(desktop_inventory(path,self.actor)["added"],0)
