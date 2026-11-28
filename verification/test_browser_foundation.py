"""Real-browser acceptance using Django's isolated live test server."""
from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright
from core.models import User


class FoundationBrowserTests(StaticLiveServerTestCase):
    def test_real_login_locales_layout_and_roles(self):
        password = "Browser-only!39z"
        User.objects.create_user("browser_admin", password=password, role="admin")
        User.objects.create_user("browser_staff", password=password)
        artifacts = Path(__file__).parent / "artifacts"
        artifacts.mkdir(exist_ok=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for language, direction in (("en", "ltr"), ("hu", "ltr"), ("ar", "rtl")):
                page.goto(self.live_server_url + "/login/")
                page.locator("#language").select_option(language)
                page.locator("form.language button").click()
                self.assertEqual(page.locator("html").get_attribute("dir"), direction)
                page.locator("#username").fill("browser_admin")
                page.locator("#password").fill(password)
                page.locator("section.login button").click()
                page.wait_for_url(self.live_server_url + "/")
                page.goto(self.live_server_url + "/users/")
                self.assertIn("browser_staff", page.locator("tbody").inner_text())
                for width, height in ((1440, 900), (768, 1024), (390, 844)):
                    page.set_viewport_size({"width": width, "height": height})
                    page.screenshot(path=str(artifacts / f"m1-users-{language}-{width}.png"), full_page=True)
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"),
                                    f"Page overflow {language}/{width}")
                page.locator('form[action="/logout/"] button').click()
                page.wait_for_url("**/login/")
            page.locator("#username").fill("browser_staff")
            page.locator("#password").fill(password)
            page.locator("section.login button").click()
            page.wait_for_url(self.live_server_url + "/")
            denied = page.goto(self.live_server_url + "/users/")
            self.assertEqual(denied.status, 403)
            self.assertFalse(errors, errors)
            browser.close()
