"""File-backed disposable DB for real concurrent SQLite acceptance checks."""
from copy import deepcopy
from config.settings import *  # noqa: F403

DATABASES = deepcopy(DATABASES)  # noqa: F405
DATABASES["default"]["TEST"] = {"NAME": BASE_DIR / "runtime" / "verification-concurrency.sqlite3"}  # noqa: F405
