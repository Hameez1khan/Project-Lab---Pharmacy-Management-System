# Khalis Dawa Web

Khalis Dawa Web is an independent browser-based pharmacy management system. The original PyQt desktop project is a read-only functional reference and is never used as this application's runtime database or dependency.

## Features

- Administrator and pharmacist accounts with server-side permissions, CSRF protection and sessions.
- English, Hungarian and Arabic interface support, including Arabic right-to-left layouts.
- Product, batch, expiry and audited stock-adjustment management.
- Barcode-friendly POS, FEFO allocation, partial multi-batch sales, prescription records, receipts and returns.
- Suppliers, purchase orders, partial/direct receiving, purchase history and reorder suggestions.
- Dashboard chart, sales, inventory, expiry, movement and supplier reports.
- Excel export/import with validation and duplicate handling; desktop workbook v1-v4 inventory-only import.
- Exact SQLite backup and restore, with a safety copy and logout after restoration.
- Checkout and lookup performance statistics.

## Local setup

Requires Python 3.13 on Windows PowerShell.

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

Open http://127.0.0.1:8010. Choose your own administrator credentials; none are embedded or copied from the desktop application. The local database and per-installation signing key are stored in ignored `runtime/` files.

## Synthetic demonstration data

For a fresh local installation, create a synthetic catalogue, batches and recent sales:

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo --username demo_admin --password "Choose-A-Strong-Password" --with-sales
```

This creates 12 synthetic products, 24 batches and 14 recent sales only when the local database has no sales. It does not use desktop data or desktop credentials.

## Tests and static production build

```powershell
.\.venv\Scripts\python.exe manage.py test core.tests --verbosity 2
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

The comprehensive file-backed SQLite verification suite is documented in `verification/README.md`.

## Local production-style start

```powershell
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8010 config.wsgi:application
```

`WEB_DB_PATH` overrides must resolve inside this repository. `WEB_DEBUG` defaults to `0`. Set `WEB_HTTPS=1` only behind an HTTPS-capable reverse proxy and configure the production host allow-list before binding beyond localhost.

## Verification status

Milestones 1-4 were independently approved by the dedicated verifier agent. Milestone 5 was completed and regression-tested during coordinator continuity after both original agents exhausted their service allowance. See `verification/APPROVALS.md` for the detailed evidence and this limitation.
