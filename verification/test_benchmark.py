import json
import math
import platform
import statistics
import time
from datetime import timedelta
from pathlib import Path
from uuid import uuid4
from django.conf import settings
from django.db.models import Sum
from django.test import TransactionTestCase
from django.utils import timezone
from core.models import User,Product,Batch,Sale
from core.sales import checkout


class RepresentativeBenchmarkTests(TransactionTestCase):
    def test_representative_inventory_and_checkout_measurements(self):
        self.assertNotIn("memory",str(settings.DATABASES["default"]["NAME"]),"Use verification.file_settings")
        actor=User.objects.create_user("benchmark_staff",role="pharmacist")
        products=Product.objects.bulk_create([Product(name=f"Verification medicine {i:04d}",dosage_form="Tablet",barcode=f"{1000000000000+i}",category="Verification",selling_price=100,purchase_cost=40) for i in range(1000)])
        today=timezone.localdate()
        Batch.objects.bulk_create([Batch(product=product,batch_number=f"B{j}",expiry_date=today+timedelta(days=30+j*30),quantity=100,purchase_cost=40) for product in products for j in range(3)])
        measurements={"checkout":[],"barcode_http":[],"search_http":[],"receipt_http":[]}
        sale_ids=[]
        for i in range(50):
            started=time.perf_counter()
            sale=checkout([{"product_id":products[i*3+j].pk,"quantity":5} for j in range(3)],"cash",actor,uuid4())
            measurements["checkout"].append((time.perf_counter()-started)*1000)
            sale_ids.append(sale.pk)
        self.client.force_login(actor)
        for i in range(20):
            for kind,url in (("barcode_http",f"/pos/?q={products[i].barcode}"),("search_http","/pos/?q=Verification"),("receipt_http",f"/sales/{sale_ids[i]}/receipt/")):
                started=time.perf_counter();response=self.client.get(url)
                measurements[kind].append((time.perf_counter()-started)*1000)
                self.assertEqual(response.status_code,200)
        self.assertEqual(Sale.objects.count(),50)
        self.assertEqual(Batch.objects.aggregate(total=Sum("quantity"))["total"],300000-750)
        def summary(values):
            values=sorted(values)
            return {"samples":len(values),"average_ms":round(statistics.mean(values),3),"median_ms":round(statistics.median(values),3),"maximum_ms":round(max(values),3),"p95_ms":round(values[math.ceil(len(values)*.95)-1],3)}
        report={"environment":platform.platform(),"python":platform.python_version(),"products":1000,"batches":3000,"sale_transactions":50,"lines_per_checkout":3,"units_per_checkout":15,"scope":"local service and Django HTTP processing; no user interaction; synthetic verification records", "results":{kind:summary(values) for kind,values in measurements.items()}}
        output=Path(__file__).parent/"artifacts"/"benchmark.json";output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(json.dumps(report))
