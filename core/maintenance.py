"""Single-process shared/exclusive gate for requests, jobs and database replacement."""
from contextlib import contextmanager
from threading import Condition,local

_condition=Condition();_active=0;_exclusive=False;_waiting=0;_thread=local()

@contextmanager
def shared_access():
    global _active
    if getattr(_thread,"depth",0):
        _thread.depth+=1
        try:yield
        finally:_thread.depth-=1
        return
    with _condition:
        while _exclusive or _waiting:_condition.wait()
        _active+=1
    _thread.depth=1
    try:yield
    finally:
        _thread.depth=0
        with _condition:_active-=1;_condition.notify_all()

@contextmanager
def exclusive_access():
    global _exclusive,_waiting
    if getattr(_thread,"depth",0):raise RuntimeError("Restore must run outside a request/shared job")
    with _condition:
        _waiting+=1
        try:
            while _exclusive or _active:_condition.wait()
            _exclusive=True
        finally:_waiting-=1
    try:yield
    finally:
        with _condition:_exclusive=False;_condition.notify_all()

class MaintenanceMiddleware:
    def __init__(self,get_response):self.get_response=get_response
    def __call__(self,request):
        from django.db import connections
        with shared_access():
            try:return self.get_response(request)
            finally:
                if not any(connection.in_atomic_block for connection in connections.all()):connections.close_all()
