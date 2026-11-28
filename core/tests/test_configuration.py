import os
import subprocess
import sys
from django.conf import settings
from django.test import SimpleTestCase

class ConfigurationTests(SimpleTestCase):
    def test_database_paths_outside_project_are_rejected(self):
        for path in (settings.REFERENCE_DIR / "database" / "pharmacy.db", settings.BASE_DIR.parent / "unrelated.sqlite3"):
            env = {**os.environ, "WEB_DB_PATH": str(path), "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run([sys.executable, "-c", "import config.settings"], cwd=settings.BASE_DIR,
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must remain inside", result.stderr)

    def test_production_defaults_and_local_database(self):
        self.assertFalse(settings.DEBUG)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
        self.assertEqual(settings.DATABASES["default"]["OPTIONS"]["transaction_mode"], "IMMEDIATE")
