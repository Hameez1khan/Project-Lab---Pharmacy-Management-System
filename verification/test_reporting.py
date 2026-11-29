from datetime import datetime, time, timedelta
from decimal import Decimal
from uuid import uuid4
from django.test import TestCase
from django.utils import timezone
from core.models import User,Product,Batch,Sale,PerformanceMetric
from core.sales import checkout,return_sale
from core.reporting import report_data,dashboard_data
from core.performance import performance_statistics
from core.purchasing import reorder_suggestions


class ReportingAcceptanceTests(TestCase):
    def setUp(self):
        self.actor=User.objects.create_user("report_verifier",password="Verifier-report!39",role="admin")
        self.product=Product.objects.create(name="Report medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=50,min_stock=15)
        self.today=timezone.localdate()
        Batch.objects.create(product=self.product,batch_number="REPORT",expiry_date=self.today+timedelta(days=20),quantity=10,purchase_cost=50)

    def test_refunds_use_their_own_date_and_dashboard_zero_fills(self):
        sale=checkout([{"product_id":self.product.pk,"quantity":3}],"cash",self.actor,uuid4())
        return_sale(sale.pk,[{"sale_line_id":sale.lines.get().pk,"quantity":1}],self.actor,uuid4(),"Customer return")
        yesterday=self.today-timedelta(days=1)
        Sale.objects.filter(pk=sale.pk).update(created_at=timezone.make_aware(datetime.combine(yesterday,time(23,55))))
        report=report_data(self.today,self.today)
        self.assertEqual(report["summary"],{"receipts":0,"gross_sales":Decimal(0),"refunds":Decimal(100),"net_sales":Decimal(-100)})
        dashboard=dashboard_data()
        self.assertEqual(len(dashboard["trend"]),30)
        self.assertEqual(dashboard["trend"][-2]["net"],300)
        self.assertEqual(dashboard["trend"][-1]["net"],-100)
        self.assertTrue(all(row["net"]==0 for row in dashboard["trend"][:-2]))
        self.assertEqual(dashboard["summary"]["net_sales"],200)
        self.assertEqual(dashboard["return_count"],1)

    def test_reorder_report_uses_the_same_values_as_purchasing(self):
        row=reorder_suggestions()[0]
        report=report_data(self.today,self.today,"reorder")
        self.assertEqual(report["rows"][0],[self.product.name,row["usable_stock"],row["outstanding"],row["reorder_point"],row["target"],row["suggested"]])

    def test_expiry_value_and_low_stock_include_actual_inventory(self):
        report=report_data(self.today,self.today,"expiry")
        self.assertEqual(report["rows"][0][-1],Decimal(500))
        report=report_data(self.today,self.today,"low_stock")
        self.assertIn(self.product.name,str(report["rows"]))
        self.assertEqual(dashboard_data()["low_count"],1)

    def test_monthly_totals_and_mover_report(self):
        checkout([{"product_id":self.product.pk,"quantity":3}],"card",self.actor,uuid4())
        report=report_data(self.today.replace(day=1),self.today,"monthly")
        self.assertEqual(report["rows"][0],[self.today.strftime("%Y-%m"),1,Decimal(300),Decimal(0),Decimal(300)])
        self.assertEqual(report_data(self.today,self.today,"fast")["rows"][0],[self.product.name,3,0,3,Decimal(300)])

    def test_invalid_date_range_rejected(self):
        with self.assertRaises(ValueError):report_data(self.today,self.today-timedelta(days=1))
        with self.assertRaises(ValueError):report_data("not-a-date",self.today)

    def test_metrics_distribution_and_no_patient_fields(self):
        PerformanceMetric.objects.all().delete()
        for duration in (1,2,3,4,100):PerformanceMetric.objects.create(operation="verification",phase="total",duration_ms=duration,kind="processing")
        row=performance_statistics()[0]
        self.assertEqual((row["count"],row["average"],row["median"],row["maximum"],row["p95"]),(5,22,3,100,100))
        fields={field.name for field in PerformanceMetric._meta.fields}
        self.assertFalse(fields & {"customer_name","customer_identity","barcode","query","password"})
