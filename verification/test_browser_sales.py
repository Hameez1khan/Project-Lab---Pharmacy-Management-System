from datetime import timedelta
from pathlib import Path
from decimal import Decimal
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright
from core.models import User, Product, Batch, Sale, SaleReturn, Prescription


class SalesBrowserTests(StaticLiveServerTestCase):
    def test_scanner_cart_rx_checkout_receipt_partial_return_and_locales(self):
        password="Browser-only!39z"
        User.objects.create_user("sales_browser",password=password,role="pharmacist")
        product=Product.objects.create(name="Verification Rx medicine",dosage_form="Tablet",barcode="1234567890123",
            category="Verification",selling_price="120.50",purchase_cost="80.25",prescription_required=True)
        Batch.objects.create(product=product,batch_number="EARLY",expiry_date=timezone.localdate()+timedelta(days=10),quantity=2,purchase_cost=80,discount_percent=10)
        Batch.objects.create(product=product,batch_number="LATE",expiry_date=timezone.localdate()+timedelta(days=60),quantity=5,purchase_cost=80)
        artifacts=Path(__file__).parent/"artifacts"; artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser=p.chromium.launch(channel="msedge",headless=True)
            page=browser.new_page(viewport={"width":1440,"height":900})
            errors=[]; page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(self.live_server_url+"/login/")
            page.locator("#username").fill("sales_browser"); page.locator("#password").fill(password)
            page.locator("section.login button").click(); page.wait_for_url(self.live_server_url+"/")
            page.goto(self.live_server_url+"/pos/")
            page.locator("#q").fill(product.barcode); page.locator("#q").press("Enter")
            self.assertEqual(page.locator("article.product-card").count(),1)
            self.assertIn("108.45",page.locator("article.product-card").inner_text())
            page.locator("article.product-card input[name=quantity]").fill("4")
            page.locator("article.product-card button").click()
            self.assertIn("433.80",page.locator("section.cart").inner_text())
            page.locator("#payment").select_option("card")
            page.locator("#customer_name").fill("Verification Person")
            page.locator("#customer_identity").fill("123456789")
            page.screenshot(path=str(artifacts/"m3-pos-en-1440.png"),full_page=True)
            page.locator('form[action="/pos/checkout/"] button').click()
            page.wait_for_url("**/receipt/")
            receipt_url=page.url
            self.assertIn("433.80",page.locator("main").inner_text())
            self.assertIn("EARLY",page.locator("main").inner_text())
            self.assertIn("LATE",page.locator("main").inner_text())
            with page.expect_download() as download:
                page.locator('a[href="?download=1"]').click()
            download.value.save_as(str(artifacts/"m3-sale-receipt.html"))
            page.goto(receipt_url.replace("/receipt/","/return/"))
            page.locator('input[name^="quantity_"]').fill("1")
            page.locator("#reason").fill("Customer return")
            page.locator("main button.primary").click(); page.wait_for_url("**/returns/*/")
            self.assertIn("108.45",page.locator("main").inner_text())
            for language in ("en","hu","ar"):
                page.locator("#language").select_option(language); page.locator("form.language button").click()
                for route in ("/pos/","/sales/","/prescriptions/","/returns/"):
                    page.goto(self.live_server_url+route)
                    for width in (1440,768,390):
                        page.set_viewport_size({"width":width,"height":900})
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),f"{route}/{language}/{width}")
                        page.screenshot(path=str(artifacts/f"m3-{route.strip('/')}-{language}-{width}.png"),full_page=True)
            self.assertFalse(errors,errors)
            browser.close()
        self.assertEqual(Sale.objects.count(),1)
        self.assertEqual(Sale.objects.get().total,Decimal("433.80"))
        self.assertEqual(SaleReturn.objects.get().total,Decimal("108.45"))
        self.assertEqual(Prescription.objects.count(),1)
        self.assertEqual(dict(Batch.objects.values_list("batch_number","quantity")),{"EARLY":1,"LATE":3})
