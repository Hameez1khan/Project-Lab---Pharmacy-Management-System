import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from django.conf import settings
from django.contrib.sessions.models import Session
from django.test import TransactionTestCase
from django.utils import timezone
from datetime import timedelta
from uuid import uuid4
from core.models import User, Product, Batch, Sale
from core.sales import checkout
from core.backup import create_backup, restore_backup, validate_backup, local_path
from verification.backup_support import ReadOnlyBackupAliasMixin


class BackupAcceptanceTests(ReadOnlyBackupAliasMixin, TransactionTestCase):
    def setUp(self):
        self.assertNotIn("memory",str(settings.DATABASES["default"]["NAME"]),"Run using --settings=verification.file_settings")
        self.temp=TemporaryDirectory(dir=Path(settings.BASE_DIR)/".tmp")
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"backup.sqlite3"
        self.actor=User.objects.create_user("backup_verifier",password="Backup-only!39",role="admin")
        self.product=Product.objects.create(name="Before restore",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=40)

    def test_exact_restore_keeps_safety_copy_and_revokes_sessions(self):
        Session.objects.create(session_key="verification-session",session_data="test",expire_date=timezone.now()+timedelta(days=1))
        create_backup(self.path,self.actor)
        self.product.name="After backup";self.product.save()
        safety=restore_backup(self.path,self.actor)
        self.addCleanup(safety.unlink,missing_ok=True)
        self.assertEqual(Product.objects.get().name,"Before restore")
        self.assertFalse(Session.objects.exists())
        with closing(sqlite3.connect(safety)) as saved:
            self.assertEqual(saved.execute("SELECT name FROM core_product").fetchone()[0],"After backup")
        self.assertTrue(User.objects.get().check_password("Backup-only!39"))

    def test_schema_trigger_and_missing_admin_backups_rejected_without_mutation(self):
        for mutation in ("CREATE TRIGGER malicious AFTER INSERT ON core_product BEGIN DELETE FROM core_product; END", "DELETE FROM core_user"):
            create_backup(self.path,self.actor)
            with closing(sqlite3.connect(self.path)) as database:
                database.execute(mutation);database.commit()
            with self.assertRaises(ValueError):restore_backup(self.path,self.actor)
            self.assertEqual(Product.objects.get().name,"Before restore")

    def test_invalid_files_and_external_paths_are_rejected(self):
        self.path.write_bytes(b"not sqlite")
        with self.assertRaises(ValueError):validate_backup(self.path)
        with self.assertRaises(ValueError):local_path(settings.REFERENCE_DIR/"database"/"pharmacy.db")
        with self.assertRaises(ValueError):local_path(settings.BASE_DIR.parent/"other.sqlite3")
        with self.assertRaises(ValueError):create_backup(settings.DATABASES["default"]["NAME"],self.actor)

    def test_pharmacist_cannot_backup_restore(self):
        staff=User.objects.create_user("backup_staff",role="pharmacist")
        with self.assertRaises(PermissionError):create_backup(self.path,staff)
        with self.assertRaises(PermissionError):restore_backup(self.path,staff)

    def test_semantically_inconsistent_sale_is_rejected(self):
        Batch.objects.create(product=self.product,batch_number="BACKUP",expiry_date=timezone.localdate()+timedelta(days=60),quantity=10,purchase_cost=40)
        checkout([{"product_id":self.product.pk,"quantity":2}],"cash",self.actor,uuid4())
        create_backup(self.path,self.actor)
        with closing(sqlite3.connect(self.path)) as database:
            database.execute("UPDATE core_sale SET total=999")
            database.commit()
        with self.assertRaises(ValueError):restore_backup(self.path,self.actor)
        self.assertEqual(Sale.objects.get().total,200)
        self.assertEqual(Batch.objects.get().quantity,8)

    def test_stale_admin_object_is_rechecked_before_restore(self):
        create_backup(self.path,self.actor)
        User.objects.filter(pk=self.actor.pk).update(role="pharmacist")
        with self.assertRaises(PermissionError):restore_backup(self.path,self.actor)
        self.assertEqual(User.objects.get().role,"pharmacist")
