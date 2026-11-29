import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass,field
from pathlib import Path
from django.conf import settings
from django.db import connections,close_old_connections
from .maintenance import shared_access
from .models import User
from .workbook import export_book,import_book,sheet
from .desktop_import import desktop_inventory
from .backup import create_backup,restore_backup
from .reporting import report_data
from .i18n import CATALOG,tr

_executor=ThreadPoolExecutor(max_workers=2,thread_name_prefix="data")
_slots=threading.BoundedSemaphore(2)
_lock=threading.Lock()
JOBS={}
DIRECTORY=settings.RUNTIME/"jobs"
DIRECTORY.mkdir(exist_ok=True)

@dataclass
class Job:
    id:str
    owner:int
    action:str
    language:str
    status:str="queued"
    created:float=field(default_factory=time.time)
    result:dict=field(default_factory=dict)
    error:str=""
    output:Path|None=None

def submit_job(actor,action,language="en",uploaded=None,parameters=None):
    if not actor.is_admin:raise PermissionError("forbidden")
    if action not in ("export_data","export_report","backup","merge_data","desktop_inventory","restore"):raise ValueError("invalid_form")
    with _lock:
        for key,job in list(JOBS.items()):
            if job.status in ("completed","failed") and time.time()-job.created>86400:
                if job.output:job.output.unlink(missing_ok=True)
                del JOBS[key]
    if not _slots.acquire(blocking=False):raise ValueError("jobs_busy")
    job=Job(uuid.uuid4().hex,actor.pk,action,language)
    with _lock:JOBS[job.id]=job
    try:_executor.submit(run_job,job,uploaded,parameters or {})
    except RuntimeError:
        with _lock:JOBS.pop(job.id,None)
        _slots.release()
        raise ValueError("jobs_busy") from None
    return job

def run_job(job,uploaded,parameters):
    close_old_connections();job.status="running"
    try:
        if job.action=="restore":
            with shared_access():
                actor=User.objects.get(pk=job.owner)
                if not actor.is_admin:raise PermissionError("forbidden")
                connections.close_all()
            safety=restore_backup(uploaded,actor)
            job.result={"restored":True,"safety_backup":safety.name}
        else:
            with shared_access():
                actor=User.objects.get(pk=job.owner)
                if not actor.is_admin:raise PermissionError("forbidden")
                if job.action=="export_data":
                    job.output=DIRECTORY/(job.id+".xlsx");export_book(job.output,actor,job.language)
                elif job.action=="backup":
                    job.output=DIRECTORY/(job.id+".sqlite3");create_backup(job.output,actor)
                elif job.action in ("merge_data","desktop_inventory"):
                    job.result=(desktop_inventory if job.action=="desktop_inventory" else import_book)(uploaded,actor)
                elif job.action=="export_report":
                    from openpyxl import Workbook
                    report=report_data(parameters["start"],parameters["end"],parameters["kind"])
                    book=Workbook();book.remove(book.active)
                    sheet(book,tr("report",job.language),[tr(key,job.language) for key in report["headers"]],report["rows"],job.language=="ar")
                    job.output=DIRECTORY/(job.id+".xlsx");book.save(job.output)
                connections.close_all()
        job.status="completed"
    except Exception as exc:
        job.error=str(exc) if isinstance(exc,(ValueError,PermissionError)) and str(exc) in CATALOG else "data_failed"
        job.status="failed"
        if job.output:job.output.unlink(missing_ok=True);job.output=None
        logging.getLogger(__name__).warning("Data job %s failed (%s): %s",job.id,type(exc).__name__,job.error)
    finally:
        if uploaded:Path(uploaded).unlink(missing_ok=True)
        connections.close_all();_slots.release()

def get_job(job_id,actor):
    job=JOBS.get(job_id)
    if not actor.is_admin or job is None or job.owner!=actor.pk:raise PermissionError("forbidden")
    return job
