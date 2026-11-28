# Khalis Dawa Web

Independent browser application. The desktop project is a read-only reference, never a runtime dependency.

## Current development gate

Milestones 1-3 independently approved: authentication, inventory/audit, FEFO sales, prescriptions and returns. Milestone 4 purchasing/reorder is implemented and awaiting its final independent correction review. Dashboard/reporting/data exchange/performance and final integration remain pending. See verification/APPROVALS.md for evidence and current gate decisions.

## Local setup (PowerShell, Python 3.13)

```powershell
py -3.13 -m venv .venv
New-Item -ItemType Directory -Force .tmp,.cache | Out-Null
$env:TEMP="$PWD\.tmp"
$env:TMP=$env:TEMP
.\.venv\Scripts\python.exe -m pip install --cache-dir .cache/pip -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8010 --insecure
```

Open http://127.0.0.1:8010. Choose your own administrator credentials; none are embedded or copied from the desktop. Superusers have administrator authorization. Use Team members to create pharmacist or administrator accounts. Database and per-installation signing key are stored under ignored runtime/. Never commit these files.

## Tests and static production build

```powershell
.\.venv\Scripts\python.exe manage.py test core.tests --verbosity 2
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

All WEB_DB_PATH overrides must resolve inside this repository. WEB_DEBUG defaults to 0. WEB_HTTPS=1 enables secure cookies for a future HTTPS deployment; deployment is not yet approved. Production static serving and full deployment hardening are a later acceptance gate.
