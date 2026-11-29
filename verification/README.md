# Independent verification

These tests belong to the independent verifier. Application code belongs to the developer. Gate decisions and defects are recorded in APPROVALS.md; final scope is tracked in ACCEPTANCE.md.

Run from the KhalisDawa-Web repository, never from the desktop reference:

```powershell
$env:TEMP="$PWD\.tmp"
$env:TMP=$env:TEMP
$env:PIP_CACHE_DIR="$PWD\.cache\pip"
$env:PYTHONPYCACHEPREFIX="$PWD\.cache\verification-pycache"
.\.venv\Scripts\python.exe -m pip install -r verification/requirements.txt
.\.venv\Scripts\python.exe manage.py test verification core.tests --settings=verification.file_settings -v 2
```

The complete suite uses a disposable file-backed database at runtime/verification-concurrency.sqlite3 to exercise actual SQLite writer contention. Do not run two suites using that filename simultaneously. This is not the app runtime database. Tests create synthetic users/products/transactions, then destroy their test database.

Browser tests use installed Microsoft Edge through Playwright's msedge channel, in headless mode. They launch Django's isolated local test server themselves, use real forms and sessions, inspect persisted results, and capture screenshots under ignored verification/artifacts/. No desktop imports, original database connections, or copied credentials are used. Test-only passwords are not login credentials for the running app.

If Edge is unavailable, install a Playwright browser within this repository, set PLAYWRIGHT_BROWSERS_PATH accordingly, and update the test launch configuration explicitly. Do not report browser verification as passed when it was skipped.

The coordinator maintains original-project preservation checks under protection/. Their successful end-of-run verification is mandatory for final acceptance.
