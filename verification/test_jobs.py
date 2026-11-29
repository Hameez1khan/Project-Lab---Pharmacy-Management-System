import threading
import time
from pathlib import Path
from unittest.mock import patch
from django.conf import settings
from django.test import TransactionTestCase
from core.models import User,Product
from core import jobs


class BackgroundJobAcceptanceTests(TransactionTestCase):
    def setUp(self):
        self.assertNotIn("memory",str(settings.DATABASES["default"]["NAME"]),"Run using --settings=verification.file_settings")
        self.actor=User.objects.create_user("job_owner",role="admin")
        self.other=User.objects.create_user("other_admin",role="admin")
        self.staff=User.objects.create_user("job_staff",role="pharmacist")
        Product.objects.create(name="Background medicine",dosage_form="Tablet",barcode="1234567890123",category="Verification",selling_price=100,purchase_cost=40)
        self.created=[]

    def finish(self,job):
        deadline=time.monotonic()+30
        while job.status not in ("completed","failed") and time.monotonic()<deadline:time.sleep(.02)
        self.assertIn(job.status,("completed","failed"),"Background worker did not finish")
        return job

    def tearDown(self):
        for job in self.created:
            self.finish(job)
            if job.output:job.output.unlink(missing_ok=True)
            jobs.JOBS.pop(job.id,None)
        super().tearDown()

    def test_actual_export_runs_in_worker_and_is_owner_restricted(self):
        job=jobs.submit_job(self.actor,"export_data")
        self.created.append(job)
        self.finish(job)
        self.assertEqual(job.status,"completed",job.error)
        self.assertTrue(job.output.is_file())
        self.assertEqual(jobs.get_job(job.id,self.actor),job)
        for actor in (self.other,self.staff):
            with self.assertRaises(PermissionError):jobs.get_job(job.id,actor)
        self.actor.role="pharmacist";self.actor.save()
        with self.assertRaises(PermissionError):jobs.get_job(job.id,self.actor)

    def test_workers_are_bounded_and_submission_returns_without_waiting(self):
        release=threading.Event();entered=threading.Event()
        original=jobs.export_book
        def delayed(*args,**kwargs):
            entered.set()
            if not release.wait(15):raise RuntimeError("Verification worker timeout")
            return original(*args,**kwargs)
        with patch.object(jobs,"export_book",side_effect=delayed):
            try:
                started=time.monotonic()
                first=jobs.submit_job(self.actor,"export_data");self.created.append(first)
                self.assertLess(time.monotonic()-started,2)
                self.assertTrue(entered.wait(5))
                second=jobs.submit_job(self.actor,"export_data");self.created.append(second)
                with self.assertRaises(ValueError):jobs.submit_job(self.actor,"export_data")
            finally:
                release.set()
                for job in self.created:self.finish(job)
        self.assertTrue(all(job.status=="completed" for job in self.created))

    def test_failed_upload_is_removed_and_safe_error_returned(self):
        uploaded=settings.RUNTIME/"jobs"/"verification-invalid.xlsx"
        uploaded.write_bytes(b"bad upload")
        self.addCleanup(uploaded.unlink,missing_ok=True)
        job=jobs.submit_job(self.actor,"merge_data",uploaded=uploaded);self.created.append(job)
        self.finish(job)
        self.assertEqual(job.status,"failed")
        self.assertIn(job.error,("invalid_workbook","data_failed"))
        self.assertFalse(uploaded.exists())
        self.assertIsNone(job.output)
