import threading
from concurrent.futures import ThreadPoolExecutor
from django.test import SimpleTestCase
from core.maintenance import shared_access, exclusive_access


class MaintenanceGateTests(SimpleTestCase):
    def test_restore_waits_for_running_request_and_blocks_new_readers(self):
        first_entered=threading.Event();release_first=threading.Event()
        writer_entered=threading.Event();release_writer=threading.Event()
        new_entered=threading.Event();order=[]
        def first():
            with shared_access():
                first_entered.set()
                if not release_first.wait(10):raise RuntimeError("first request timeout")
                with shared_access():order.append("nested request finished")
        def writer():
            with exclusive_access():
                order.append("restore entered");writer_entered.set()
                if not release_writer.wait(10):raise RuntimeError("restore timeout")
                order.append("restore finished")
        def new_reader():
            with shared_access():order.append("new request entered");new_entered.set()
        with ThreadPoolExecutor(max_workers=3) as pool:
            a=pool.submit(first)
            try:
                self.assertTrue(first_entered.wait(3))
                b=pool.submit(writer)
                self.assertFalse(writer_entered.wait(.1))
                release_first.set()
                self.assertTrue(writer_entered.wait(3))
                c=pool.submit(new_reader)
                self.assertFalse(new_entered.wait(.1))
                release_writer.set()
                for future in (a,b,c):future.result(timeout=3)
            finally:release_first.set();release_writer.set()
        self.assertEqual(order,["nested request finished","restore entered","restore finished","new request entered"])

    def test_restore_from_inside_request_rejected_instead_of_deadlocking(self):
        with shared_access():
            with self.assertRaises(RuntimeError):
                with exclusive_access():pass
