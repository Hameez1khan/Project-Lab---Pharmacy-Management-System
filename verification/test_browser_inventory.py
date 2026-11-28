from datetime import timedelta
from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright
from core.models import User, Product, Batch, AuditEvent


class InventoryBrowserTests(StaticLiveServerTestCase):
    def test_create_adjust_filter_and_translate_inventory(self):
        password = "Browser-only!39z"
        User.objects.create_user("inventory_browser", password=password, role="admin")
        artifacts = Path(__file__).parent / "artifacts"
        artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width":1440,"height":900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.live_server_url + "/login/")
            page.locator("#username").fill("inventory_browser")
            page.locator("#password").fill(password)
            page.locator("section.login button").click()
            page.wait_for_url(self.live_server_url + "/")
            page.goto(self.live_server_url + "/products/new/")
            for field, value in {"name":"Browser medicine", "dosage_form":"Tablet", "barcode":"1234567890123",
                "category":"Verification", "manufacturer":"Verification supplier", "selling_price":"120.50",
                "purchase_cost":"80.25", "min_stock":"5"}.items():
                page.locator(f"#id_{field}").fill(value)
            page.locator("main form button.primary").click()
            page.wait_for_url("**/products/")
            product_id = page.locator('a[href^="/products/"][href$="/edit/"]').first.get_attribute("href").split("/")[2]
            page.goto(self.live_server_url + "/batches/new/")
            page.locator("#id_product").select_option(product_id)
            for field, value in {"batch_number":"BROWSER-01","expiry_date":(timezone.localdate()+timedelta(days=20)).isoformat(),
                "quantity":"10","purchase_cost":"80.25","discount_percent":"0"}.items():
                page.locator(f"#id_{field}").fill(value)
            page.locator("main form button.primary").click()
            page.wait_for_url("**/batches/")
            adjustment_url = page.locator('a[href^="/batches/"][href$="/adjust/"]').first.get_attribute("href")
            page.goto(self.live_server_url + adjustment_url)
            page.locator("#id_change").fill("-2")
            page.locator("#id_reason").fill("Damaged packaging")
            page.locator("main form button.primary").click()
            page.wait_for_url("**/batches/")
            self.assertIn("8", page.locator("tbody").inner_text())
            page.locator("#expiry").select_option("expired")
            page.locator("form.filters button").click()
            self.assertNotIn("BROWSER-01", page.locator("tbody").inner_text())
            for language in ("en","hu","ar"):
                page.locator("#language").select_option(language)
                page.locator("form.language button").click()
                for route in ("products/", "batches/", "audit/"):
                    page.goto(self.live_server_url + "/" + route)
                    for width in (1440, 390):
                        page.set_viewport_size({"width":width,"height":900})
                        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), f"{route}/{language}/{width}")
                        page.screenshot(path=str(artifacts / f"m2-{route.strip('/')}-{language}-{width}.png"), full_page=True)
            self.assertFalse(errors, errors)
            browser.close()
        batch = Batch.objects.get(batch_number="BROWSER-01")
        self.assertEqual(batch.quantity, 8)
        self.assertEqual(AuditEvent.objects.filter(action="stock_adjusted").count(), 1)
