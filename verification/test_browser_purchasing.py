from datetime import timedelta
from pathlib import Path
from decimal import Decimal
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright
from core.models import User, Product, Batch, Supplier, PurchaseOrder, Delivery


class PurchasingBrowserTests(StaticLiveServerTestCase):
    def test_order_receive_notes_cost_default_reorder_and_locales(self):
        password="Browser-only!39z"
        User.objects.create_user("purchase_browser",password=password,role="admin")
        product=Product.objects.create(name="Browser purchase medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost="65.25",min_stock=20)
        today=timezone.localdate();artifacts=Path(__file__).parent/"artifacts";artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page(viewport={"width":1440,"height":900})
            errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(self.live_server_url+"/login/")
            page.locator("#username").fill("purchase_browser");page.locator("#password").fill(password)
            page.locator("section.login button").click();page.wait_for_url(self.live_server_url+"/")
            page.goto(self.live_server_url+"/purchasing/suppliers/new/")
            page.locator("#id_name").fill("Browser supplier")
            page.locator("#id_lead_time_days").fill("2")
            page.locator("main button.primary").click();page.wait_for_url("**/purchasing/suppliers/")
            page.goto(self.live_server_url+"/purchasing/orders/new/")
            page.locator("#id_supplier").select_option(label="Browser supplier")
            page.locator("#id_lines-0-product").select_option(str(product.pk))
            self.assertEqual(page.locator("#id_lines-0-unit_cost").input_value(),"65.25")
            page.locator("#id_lines-0-quantity").fill("10")
            self.assertEqual(page.locator(".line-total").first.inner_text(),"652.50")
            page.locator("#id_notes").fill("Call on arrival")
            page.locator("main button.primary").click();page.wait_for_url("**/purchasing/orders/*/")
            order_url=page.url
            for status in ("pending","ordered"):
                page.locator(f'form:has(input[name="status"][value="{status}"]) button').click()
            for reference,quantity in (("BROWSER-DELIVERY-1",4),("BROWSER-DELIVERY-2",6)):
                page.goto(order_url+"receive/")
                page.locator("#id_reference").fill(reference)
                page.locator("#id_notes").fill("Delivery note visible to staff")
                page.locator("#id_lines-0-quantity").fill(str(quantity))
                page.locator("#id_lines-0-batch_number").fill("BROWSER-LOT")
                page.locator("#id_lines-0-expiry_date").fill(str(today+timedelta(days=365)))
                page.locator("main button.primary").click();page.wait_for_url("**/purchasing/deliveries/*/")
                self.assertIn("Delivery note visible to staff",page.locator("main").inner_text())
            page.goto(order_url)
            self.assertIn("Fully received",page.locator("main").inner_text())
            page.goto(self.live_server_url+"/purchasing/reorder/")
            page.locator("#supplier").select_option(label="Browser supplier")
            page.locator("form.filters button").click()
            page.locator(f'input[name="select_{product.pk}"]').check()
            page.locator(f'input[name="quantity_{product.pk}"]').fill("17")
            page.locator("main button.primary").click();page.wait_for_url("**/purchasing/orders/*/")
            self.assertIn("Draft",page.locator("main").inner_text())
            for language in ("en","hu","ar"):
                page.locator("#language").select_option(language);page.locator("form.language button").click()
                for route in ("/purchasing/","/purchasing/reorder/","/purchasing/deliveries/","/purchasing/suppliers/"):
                    page.goto(self.live_server_url+route)
                    if route=="/purchasing/reorder/":
                        height=page.locator("tbody tr").first.bounding_box()["height"]
                        page.locator("[data-open-dialog]").first.click()
                        self.assertIn("ceil",page.locator("dialog[open]").inner_text())
                        self.assertEqual(page.locator('dialog[open] bdi[dir="ltr"].formula').count(),4)
                        self.assertAlmostEqual(page.locator("tbody tr").first.bounding_box()["height"],height,delta=1)
                    for width in (1440,390):
                        page.set_viewport_size({"width":width,"height":900})
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),f"{route}/{language}/{width}")
                        page.screenshot(path=str(artifacts/f"m4-{route.strip('/').replace('/','-')}-{language}-{width}.png"),full_page=True)
                    if route=="/purchasing/reorder/":
                        page.keyboard.press("Escape")
                        self.assertEqual(page.locator("dialog[open]").count(),0)
            self.assertFalse(errors,errors);browser.close()
        self.assertEqual(Supplier.objects.count(),1)
        self.assertEqual(Delivery.objects.count(),2)
        self.assertEqual(Batch.objects.get().quantity,10)
        self.assertEqual(Batch.objects.get().purchase_cost,Decimal("65.25"))
        self.assertEqual(PurchaseOrder.objects.order_by("pk").first().status,"fully_received")
        self.assertEqual(PurchaseOrder.objects.order_by("pk").last().lines.get().quantity,17)
