import sqlite3
import uuid
import copy
from pathlib import Path
from contextlib import closing
from django.conf import settings
from django.db import connections
from django.core.exceptions import ValidationError
from .maintenance import shared_access,exclusive_access
from .purchasing import require_admin

def local_path(value):
    path=Path(value).resolve()
    if settings.BASE_DIR not in path.parents or settings.REFERENCE_DIR in path.parents:raise ValueError("invalid_path")
    return path

def readonly(path):
    conn=sqlite3.connect(local_path(path).as_uri()+"?mode=ro",uri=True)
    conn.execute("PRAGMA trusted_schema=OFF")
    conn.execute("PRAGMA query_only=ON")
    return conn

def schema(conn):
    return {(row[0],row[1]):row[2] for row in conn.execute("SELECT type,name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}

def validate_backup(path):
    path=local_path(path)
    if not path.is_file() or path.stat().st_size>150*1024*1024:raise ValueError("file_too_large")
    try:
        with closing(readonly(path)) as source,closing(readonly(settings.DATABASES["default"]["NAME"])) as current:
            if schema(source)!=schema(current):raise ValueError("invalid_backup")
            if list(source.execute("SELECT app,name FROM django_migrations ORDER BY app,name"))!=list(current.execute("SELECT app,name FROM django_migrations ORDER BY app,name")):raise ValueError("invalid_backup")
            if source.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or source.execute("PRAGMA foreign_key_check").fetchone():raise ValueError("invalid_backup")
            if source.execute("SELECT count(*) FROM core_user WHERE is_active=1 AND (role='admin' OR is_superuser=1)").fetchone()[0]<1:raise ValueError("invalid_backup")
    except sqlite3.DatabaseError as exc:raise ValueError("invalid_backup") from exc
    validate_semantics(path)
    return path

def validate_semantics(path):
    from .integrity import validate_business_integrity
    from .workbook import MODELS
    alias="backup_"+uuid.uuid4().hex
    configuration=copy.deepcopy(connections.databases["default"])
    configuration["NAME"]=local_path(path).as_uri()+"?mode=ro"
    configuration["OPTIONS"]={"uri":True,"timeout":5}
    connections.databases[alias]=configuration
    try:
        connections[alias].cursor().execute("PRAGMA trusted_schema=OFF")
        connections[alias].cursor().execute("PRAGMA query_only=ON")
        for model in MODELS:
            for item in model.objects.using(alias).iterator():
                for field in model._meta.fields:
                    if not field.is_relation:
                        field.clean(getattr(item,field.attname),item)
        validate_business_integrity(using=alias)
    except (ValidationError,ValueError,TypeError,ArithmeticError) as exc:raise ValueError("invalid_backup") from exc
    finally:
        connections[alias].close()
        del connections[alias]
        del connections.databases[alias]

def create_backup(destination,actor):
    require_admin(actor)
    destination=local_path(destination);current=local_path(settings.DATABASES["default"]["NAME"])
    if destination==current:raise ValueError("invalid_path")
    with shared_access(),closing(sqlite3.connect(current)) as source,closing(sqlite3.connect(destination)) as target:
        source.backup(target)
    return destination

def restore_backup(source_path,actor):
    require_admin(actor)
    source_path=local_path(source_path);current=local_path(settings.DATABASES["default"]["NAME"])
    if source_path==current:raise ValueError("invalid_path")
    with exclusive_access():
        from .models import User
        current_actor=User.objects.filter(pk=actor.pk,is_active=True).first()
        if current_actor is None or not current_actor.is_admin:raise PermissionError("forbidden")
        validate_backup(source_path)
        connections.close_all()
        safety=settings.RUNTIME/("before-restore-"+uuid.uuid4().hex+".sqlite3")
        with closing(sqlite3.connect(current)) as original,closing(sqlite3.connect(safety)) as saved:original.backup(saved)
        try:
            with closing(readonly(source_path)) as source,closing(sqlite3.connect(current)) as target:
                source.backup(target)
                target.execute("DELETE FROM django_session")
                target.commit()
        except Exception:
            with closing(readonly(safety)) as source,closing(sqlite3.connect(current)) as target:source.backup(target)
            raise
        finally:connections.close_all()
    return safety
