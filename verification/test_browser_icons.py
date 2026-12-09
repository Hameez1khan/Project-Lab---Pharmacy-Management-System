from pathlib import Path
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import sync_playwright
from core.models import User, PerformanceMetric


class IconBrowserTests(StaticLiveServerTestCase):
    def test_login_eye_toggle_stays_inside_field(self):
        artifacts = Path(__file__).parent / 'artifacts'
        artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page()
            page.goto(self.live_server_url+'/login/')
            page.locator('#password').fill('Visibility-test-only')
            toggle = page.locator('.password-toggle')
            for width in [1440, 390]:
                page.set_viewport_size({'width':width, 'height':1000})
                for expected in ['text', 'password']:
                    toggle.click()
                    self.assertEqual(page.locator('#password').get_attribute('type'), expected)
                    self.assertEqual(toggle.inner_text(), '')
                    self.assertEqual(toggle.locator('.lucide-icon').count(), 1)
                    field = page.locator('#password').bounding_box()
                    button = toggle.bounding_box()
                    self.assertGreaterEqual(button['y'], field['y'])
                    self.assertLessEqual(button['y']+button['height'], field['y']+field['height'])
                page.locator('.password-field').screenshot(path=str(artifacts / f'login-eye-{width}.png'))
            browser.close()

    def test_purchasing_header_language_and_logout(self):
        from core.models import Product
        from core.management.commands.populate_purchasing import populate
        from django.urls import reverse
        admin = User.objects.create_user('purchasing_admin', password='Browser!Check392', role='admin')
        for index in range(3):
            Product.objects.create(name=f'Medicine {index}', barcode=f'12345678900{index}',
                selling_price=1000, purchase_cost=600, min_stock=10)
        populate(admin)
        artifacts = Path(__file__).parent / 'artifacts'
        artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width':1440, 'height':1000})
            page.goto(self.live_server_url+'/login/')
            page.locator('#username').fill('purchasing_admin')
            page.locator('#password').fill('Browser!Check392')
            page.locator('section.login button[type=submit]').click()
            page.wait_for_url(self.live_server_url+'/')
            page.goto(self.live_server_url+reverse('orders'))
            self.assertEqual(page.locator('tbody tr').count(), 12)
            self.assertEqual(page.locator('.purchase-nav [aria-current=page]').count(), 1)
            self.assertNotIn('+ Add', page.locator('.title-row a').inner_text())
            with page.expect_navigation():
                page.locator('#language-topbar').select_option('hu')
            self.assertEqual(page.locator('html').get_attribute('lang'), 'hu')
            with page.expect_navigation():
                page.locator('#language-topbar').select_option('en')
            for width in [1440, 390]:
                page.set_viewport_size({'width':width, 'height':1000})
                page.screenshot(path=str(artifacts / f'purchasing-header-{width}.png'), full_page=True)
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'))
            page.locator('.topbar-logout button').click()
            page.wait_for_url('**/login/')
            self.assertTrue(page.locator('#username').is_visible())
            browser.close()

    def test_navigation_icons_and_removed_performance(self):
        User.objects.create_user('icon_admin', password='Browser!Check392', role='admin')
        artifacts = Path(__file__).parent / 'artifacts'
        artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(self.live_server_url + '/login/')
            page.locator('#username').fill('icon_admin')
            page.locator('#password').fill('Browser!Check392')
            page.locator('section.login button[type=submit]').click()
            page.wait_for_url(self.live_server_url + '/')
            self.assertEqual(page.locator('a[href="/performance/"]').count(), 0)
            self.assertEqual(page.locator('.sidebar nav .lucide-icon').count(), 12)
            for name in ['pill', 'package', 'search', 'trash', 'layout-dashboard']:
                self.assertEqual(page.request.get(self.live_server_url + '/static/lucide/' + name + '.svg').status, 200)
            page.goto(self.live_server_url + '/settings/')
            page.locator('#old_password').fill('visibility check')
            page.locator('[data-input=old_password]').click()
            self.assertEqual(page.locator('#old_password').get_attribute('type'), 'text')
            for width in [1440, 390]:
                page.set_viewport_size({'width': width, 'height': 900})
                page.screenshot(path=str(artifacts / f'lucide-settings-{width}.png'), full_page=True)
            self.assertEqual(page.request.get(self.live_server_url + '/performance/').status, 404)
            self.assertFalse(errors, errors)
            browser.close()
        self.assertEqual(PerformanceMetric.objects.count(), 0)

    def test_report_buttons_and_grouped_cards(self):
        from datetime import timedelta
        import uuid
        from django.utils import timezone
        from core.models import Product, Batch
        from core.sales import checkout
        admin = User.objects.create_user('report_admin', password='Browser!Check392', role='admin')
        product = Product.objects.create(name='Report medicine', barcode='1234567890123', selling_price=382504, purchase_cost=100, min_stock=10)
        Batch.objects.create(product=product, batch_number='TEST', quantity=12345, purchase_cost=100,
                             expiry_date=timezone.localdate()+timedelta(days=100))
        checkout([{'product_id':product.pk, 'quantity':1}], 'cash', admin, uuid.uuid4())
        artifacts = Path(__file__).parent / 'artifacts'
        artifacts.mkdir(exist_ok=True)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel='msedge', headless=True)
            page = browser.new_page(viewport={'width':1440, 'height':1000})
            page.goto(self.live_server_url+'/login/')
            page.locator('#username').fill('report_admin')
            page.locator('#password').fill('Browser!Check392')
            page.locator('section.login button[type=submit]').click()
            page.wait_for_url(self.live_server_url+'/')
            page.goto(self.live_server_url+'/reports/')
            self.assertIn('382,504', page.locator('.stats').inner_text())
            primary = page.locator('.data-commands button.primary')
            self.assertEqual(primary.evaluate('(e)=>getComputedStyle(e).backgroundColor'), 'rgb(8, 127, 114)')
            self.assertEqual(page.locator('.data-commands .lucide-icon').count(), 6)
            page.locator('[data-open-dialog=merge-dialog]').click()
            self.assertTrue(page.locator('#merge-dialog').is_visible())
            page.locator('#merge-dialog [data-close-dialog]').click()
            for width in [1440, 390]:
                page.set_viewport_size({'width':width, 'height':1000})
                page.screenshot(path=str(artifacts / f'report-controls-{width}.png'), full_page=True)
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'))
            browser.close()
