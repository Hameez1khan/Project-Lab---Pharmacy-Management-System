from pathlib import Path
from urllib.parse import urlsplit, unquote
from django.conf import settings
from django.db.backends.base.base import BaseDatabaseWrapper


class ReadOnlyBackupAliasMixin:
    @classmethod
    def ensure_connection_patch_method(cls):
        protected = super().ensure_connection_patch_method()
        original = BaseDatabaseWrapper.ensure_connection

        def connect(connection, *args, **kwargs):
            if connection.alias.startswith("backup_"):
                uri = urlsplit(str(connection.settings_dict["NAME"]))
                raw_path = unquote(uri.path).lstrip("/") if ":" in uri.path else unquote(uri.path)
                path = Path(raw_path).resolve()
                assert uri.scheme == "file" and uri.query == "mode=ro"
                assert settings.BASE_DIR in path.parents
                assert settings.REFERENCE_DIR not in path.parents
                return original(connection, *args, **kwargs)
            return protected(connection, *args, **kwargs)

        return connect
