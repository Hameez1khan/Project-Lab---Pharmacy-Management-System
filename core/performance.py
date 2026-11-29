import logging
import math
import statistics
import time
from contextvars import ContextVar
from datetime import timedelta
from functools import wraps
from django.db import DatabaseError
from django.utils import timezone
from .models import PerformanceMetric

_metrics=ContextVar("performance_buffer",default=None)

def record_phase(operation,phase,started,kind="processing"):
    record={"operation":operation,"phase":phase,"duration_ms":max(0,(time.perf_counter()-started)*1000),"kind":kind}
    buffer=_metrics.get()
    if buffer is not None:buffer.append(record)
    else:
        try:PerformanceMetric.objects.create(**record)
        except DatabaseError:logging.getLogger(__name__).warning("Performance metric could not be persisted")

def measured(operation):
    def decorate(function):
        @wraps(function)
        def wrapped(*args,**kwargs):
            parent=_metrics.get()
            buffer=[] if parent is None else parent
            token=_metrics.set(buffer)
            started=time.perf_counter();success=False
            try:
                result=function(*args,**kwargs);success=True;return result
            finally:
                buffer.append({"operation":operation,"phase":"total","kind":"processing","duration_ms":(time.perf_counter()-started)*1000,"succeeded":success})
                _metrics.reset(token)
                if parent is None:
                    try:PerformanceMetric.objects.bulk_create([PerformanceMetric(**item) for item in buffer])
                    except DatabaseError:logging.getLogger(__name__).warning("Performance metrics could not be persisted")
        return wrapped
    return decorate

def performance_statistics(days=30):
    if days not in (7,30,60,90):raise ValueError("invalid_form")
    groups={}
    for row in PerformanceMetric.objects.filter(created_at__gte=timezone.now()-timedelta(days=days)).values("operation","phase","kind","duration_ms"):
        groups.setdefault((row["operation"],row["phase"],row["kind"]),[]).append(row["duration_ms"])
    result=[]
    for (operation,phase,kind),values in sorted(groups.items()):
        ordered=sorted(values);n=len(values)
        result.append({"operation":operation,"phase":phase,"kind":kind,"count":n,"average":round(statistics.mean(values),3),"median":round(statistics.median(values),3),"maximum":round(max(values),3),"p95":round(ordered[max(0,math.ceil(n*.95)-1)],3)})
    return result
