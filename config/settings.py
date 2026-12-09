import os
import secrets
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
REFERENCE_DIR = Path(r"C:\Users\Hamee\Downloads\Project_Lab\Project-Lab-Pharmacy-Management-System").resolve()
RUNTIME = (BASE_DIR / "runtime").resolve()
if BASE_DIR not in RUNTIME.parents or REFERENCE_DIR in RUNTIME.parents:
    raise ImproperlyConfigured("Runtime directory must remain inside KhalisDawa-Web.")
RUNTIME.mkdir(exist_ok=True)
secret_file = RUNTIME / "secret.key"
if not secret_file.exists():
    try:
        with secret_file.open("x", encoding="utf-8") as handle:
            handle.write(secrets.token_urlsafe(64))
    except FileExistsError:
        pass
SECRET_KEY = os.environ.get("WEB_SECRET_KEY") or secret_file.read_text(encoding="utf-8")
# Local development should render the bundled UI assets; disable explicitly for production-style runs.
DEBUG = os.environ.get("WEB_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
db_path = Path(os.environ.get("WEB_DB_PATH", RUNTIME / "pharmacy.sqlite3")).resolve()
if db_path == REFERENCE_DIR or REFERENCE_DIR in db_path.parents or BASE_DIR not in db_path.parents:
    raise ImproperlyConfigured("WEB_DB_PATH must remain inside KhalisDawa-Web.")
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": db_path,
    "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"}}}
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
                  "django.contrib.messages", "django.contrib.staticfiles", "core"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "core.maintenance.MaintenanceMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware", "core.middleware.LocaleMiddleware"]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True, "OPTIONS": {"context_processors": ["django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages",
        "core.i18n.context"]}}]
AUTH_USER_MODEL = "core.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"}]
LOGIN_URL = "/login/"
LANGUAGE_CODE = "en"
TIME_ZONE = "Europe/Budapest"
USE_TZ = True
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SECURE = os.environ.get("WEB_HTTPS", "0") == "1"
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_TEMP_DIR = str(RUNTIME)
FILE_UPLOAD_HANDLERS = ["core.uploads.BoundedUploadHandler","django.core.files.uploadhandler.MemoryFileUploadHandler","django.core.files.uploadhandler.TemporaryFileUploadHandler"]
CSRF_FAILURE_VIEW = "core.views.csrf_failure"
