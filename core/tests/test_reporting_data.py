import tempfile
import uuid
from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from core.models import User,Product,Batch,Sale,PerformanceMetric
from core.sales import checkout,return_sale
from core.reporting import report_data,dashboard_data
from core.workbook import export_book,import_book,read_book

class ReportingDataTests(TestCase):
    def setUp(self):
        self.admin=User.objects.create_user("manager",password="Bright!River928",role="admin")
        self.product=Product.objects.create(name="Medicine",dosage_form="Tablet",barcode="1234567890123",category="Test",selling_price=100,purchase_cost=60,min_stock=10)
        Batch.objects.create(product=self.product,batch_number="B1",expiry_date=timezone.localdate()+timedelta(days=100),quantity=10,purchase_cost=60)
        self.sale=checkout([{"product_id":self.product.pk,"quantity":3}],"cash",self.admin,uuid.uuid4())

    def test_reports_and_chart_actual_data(self):
        today=timezone.localdate()
        return_sale(self.sale.pk,[{"sale_line_id":self.sale.lines.get().pk,"quantity":1}],self.admin,uuid.uuid4(),"Customer return")
        self.assertEqual(report_data(today,today)["summary"]["net_sales"],200)
        self.assertEqual(len(dashboard_data()["trend"]),30)
        self.assertEqual(dashboard_data()["trend"][-1]["net"],200)
        cards=dashboard_data()
        self.assertEqual(cards["month_summary"]["net_sales"],200)
        self.assertEqual(cards["month_summary"]["refunds"],100)
        self.assertEqual(cards["today_receipts"],1)
        self.assertEqual(cards["returned_units"],1)
        self.assertEqual(cards["month_returns"],1)
        self.assertIsNone(cards["sales_growth"])

    def test_workbook_same_database_duplicate_and_conflict(self):
        with tempfile.TemporaryDirectory(dir=settings.RUNTIME) as directory:
            path=Path(directory)/"data.xlsx"
            export_book(path,self.admin)
            origin,records=read_book(path)
            self.assertTrue(records)
            self.assertNotIn("password",str(records))
            result=import_book(path,self.admin)
            self.assertEqual(result["added"],0)
            self.assertGreater(result["skipped"],0)
            self.product.name="Changed locally";self.product.save()
            with self.assertRaisesRegex(ValueError,"import_conflict"):import_book(path,self.admin)

    def test_all_reports_localized_and_authorized(self):
        self.client.force_login(self.admin)
        for language in ("en","hu","ar"):
            self.client.post("/language/",{"language":language})
            for kind in ("daily","monthly","movement","fast","slow","low_stock","reorder","expiry","inventory","suppliers","returns"):
                self.assertEqual(self.client.get("/reports/",{"kind":kind}).status_code,200)
            self.assertEqual(self.client.get("/").status_code,200)
            self.assertEqual(self.client.get("/performance/").status_code,404)
