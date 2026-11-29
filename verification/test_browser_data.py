from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
from core.models import User,Product,Batch
from core.sales import checkout
from core import jobs
from verification.backup_support import ReadOnlyBackupAliasMixin


class DataBrowserTests(ReadOnlyBackupAliasMixin, StaticLiveServerTestCase):
    def test_export_merge_backup_restore_through_actual_browser(self):
        self.assertNotIn("memory",str(settings.DATABASES["default"]["NAME"]))
        password="Browser-data!39z"
        actor=User.objects.create_user("data_browser",password=password,role="admin")
        product=Product.objects.create(name="Browser data medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=40)
        Batch.objects.create(product=product,batch_number="DATA",expiry_date=timezone.localdate()+timedelta(days=60),quantity=10,purchase_cost=40)
        checkout([{"product_id":product.pk,"quantity":2}],"cash",actor,uuid4())
        with TemporaryDirectory(dir=settings.BASE_DIR/".tmp") as temp:
            exported=Path(temp)/"data.xlsx";backup=Path(temp)/"backup.sqlite3"
            with sync_playwright() as p:
                browser=p.chromium.launch(channel="msedge",headless=True)
                page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
                errors=[];page.on("pageerror",lambda error:errors.append(str(error)))
                def login():
                    page.goto(self.live_server_url+"/login/")
                    page.locator("#username").fill("data_browser");page.locator("#password").fill(password)
                    page.locator("section.login button").click();page.wait_for_url(self.live_server_url+"/")
                def export(action,destination):
                    page.locator(f"form.data-job:has(input[value='{action}']) button").click()
                    row=page.locator(".data-progress-row").first
                    row.locator("a").wait_for(timeout=30000)
                    self.assertFalse("error" in (row.get_attribute("class") or ""),row.inner_text())
                    with page.expect_download() as download:row.locator("a").click()
                    download.value.save_as(destination)
                login();page.goto(self.live_server_url+"/reports/")
                export("export_data",exported)
                book=load_workbook(exported,read_only=True)
                self.assertIn("_records",book.sheetnames)
                self.assertGreaterEqual(len([sheet for sheet in book if sheet.sheet_state=="visible"]),10)
                book.close()
                page.locator("[data-open-dialog='merge-dialog']").click()
                page.locator("#merge-dialog input[type=file]").set_input_files(exported)
                page.locator("#merge-dialog form button").click()
                row=page.locator(".data-progress-row").first
                page.wait_for_function("!document.querySelector('.data-progress-row progress')")
                self.assertNotIn("error",row.get_attribute("class"),row.inner_text())
                self.assertIn("0",row.inner_text())
                export("backup",backup)
                export("export_report",Path(temp)/"report.xlsx")
                artifacts=Path(__file__).parent/"artifacts"
                page.screenshot(path=str(artifacts/"m5-data-en-1440.png"),full_page=True)
                page.locator("#language").select_option("ar");page.locator("form.language button").click()
                page.goto(self.live_server_url+"/reports/")
                page.set_viewport_size({"width":390,"height":900})
                page.locator("[data-open-dialog='desktop-dialog']").click()
                self.assertTrue(page.locator("#desktop-dialog .notice").is_visible())
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"))
                page.screenshot(path=str(artifacts/"m5-data-ar-390.png"),full_page=True)
                page.keyboard.press("Escape")
                page.locator("#language").select_option("en");page.locator("form.language button").click()
                page.goto(self.live_server_url+f"/products/{product.pk}/edit/")
                page.locator("#id_name").fill("Changed after backup")
                page.locator("form.form-panel button").click()
                page.goto(self.live_server_url+"/reports/")
                page.locator("[data-open-dialog='restore-dialog']").click()
                page.locator("#restore-dialog input[type=file]").set_input_files(backup)
                page.locator("#restore-dialog input[type=password]").fill(password)
                page.locator("#restore-dialog form button").click()
                page.locator("#data-progress a[href='/login/']").wait_for(timeout=30000)
                login();page.goto(self.live_server_url+"/products/")
                self.assertIn("Browser data medicine",page.locator("table").inner_text())
                self.assertNotIn("Changed after backup",page.locator("table").inner_text())
                self.assertFalse(errors,errors)
                browser.close()
        self.assertEqual(Product.objects.get().name,"Browser data medicine")
        self.assertEqual(Batch.objects.get().quantity,8)
        for key,job in list(jobs.JOBS.items()):
            if job.owner==actor.pk:
                if job.output:job.output.unlink(missing_ok=True)
                if job.result.get("safety_backup"):(settings.RUNTIME/job.result["safety_backup"]).unlink(missing_ok=True)
                jobs.JOBS.pop(key,None)
