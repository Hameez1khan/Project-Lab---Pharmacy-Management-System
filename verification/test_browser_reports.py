from datetime import timedelta
from pathlib import Path
from uuid import uuid4
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright
from core.models import User,Product,Batch
from core.sales import checkout,return_sale


class ReportsBrowserTests(StaticLiveServerTestCase):
    def test_actual_chart_tooltip_reports_and_locales(self):
        password="Browser-only!39z"
        actor=User.objects.create_user("reports_browser",password=password,role="admin")
        product=Product.objects.create(name="Browser report medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=50,min_stock=15)
        Batch.objects.create(product=product,batch_number="REPORT",expiry_date=timezone.localdate()+timedelta(days=20),quantity=10,purchase_cost=50)
        sale=checkout([{"product_id":product.pk,"quantity":3}],"cash",actor,uuid4())
        return_sale(sale.pk,[{"sale_line_id":sale.lines.get().pk,"quantity":1}],actor,uuid4(),"Customer return")
        artifacts=Path(__file__).parent/"artifacts";artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page(viewport={"width":1440,"height":1000})
            errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(self.live_server_url+"/login/")
            page.locator("#username").fill("reports_browser");page.locator("#password").fill(password)
            page.locator("section.login button").click();page.wait_for_url(self.live_server_url+"/")
            for language in ("en","hu","ar"):
                page.locator("#language").select_option(language);page.locator("form.language button").click()
                page.goto(self.live_server_url+"/")
                page.wait_for_function("window.Chart && Chart.getChart('sales-chart')")
                values=page.evaluate("Chart.getChart('sales-chart').data.datasets[0].data")
                self.assertEqual(values,[0]*29+[200])
                page.wait_for_function("(()=>{const c=Chart.getChart('sales-chart');return Math.abs(c.getDatasetMeta(0).data[29].y-c.scales.y.getPixelForValue(200))<1;})()")
                page.wait_for_function("Array.from(document.querySelector('#sales-chart').getContext('2d').getImageData(0,0,100,100).data).some(v=>v>0)")
                chart=page.locator("#sales-chart");chart.scroll_into_view_if_needed()
                point=page.evaluate("(()=>{const c=Chart.getChart('sales-chart');const p=c.getDatasetMeta(0).data[29];return {x:p.x,y:p.y};})()")
                rect=chart.bounding_box();page.mouse.move(rect["x"]+point["x"],rect["y"]+point["y"])
                page.wait_for_function("Chart.getChart('sales-chart').tooltip.opacity > 0.99")
                page.screenshot(path=str(artifacts/f"m5-dashboard-{language}-1440.png"),full_page=True)
                page.set_viewport_size({"width":390,"height":900})
                page.wait_for_function("document.documentElement.scrollWidth <= innerWidth+1")
                page.wait_for_function("(()=>{const c=Chart.getChart('sales-chart');return Math.abs(c.getDatasetMeta(0).data[29].y-c.scales.y.getPixelForValue(200))<1;})()")
                page.screenshot(path=str(artifacts/f"m5-dashboard-{language}-390.png"),full_page=True)
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),page.evaluate("Array.from(document.querySelectorAll('body *')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.className,e.getBoundingClientRect().width]).slice(-20)"))
                page.goto(self.live_server_url+"/reports/")
                for kind in ("daily","monthly","fast","slow","low_stock","reorder","expiry","inventory","suppliers","returns"):
                    page.locator("#kind").select_option(kind);page.locator("form.filters button").click()
                    self.assertEqual(page.locator(".error:visible").count(),0,kind)
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth+1"),kind)
                page.goto(self.live_server_url+"/performance/")
                self.assertEqual(page.locator(".error:visible").count(),0)
                page.set_viewport_size({"width":1440,"height":1000})
            self.assertFalse(errors,errors);browser.close()
