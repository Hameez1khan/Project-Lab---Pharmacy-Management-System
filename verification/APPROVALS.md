# Independent verification ledger

## Initial state

2026-11-29: Coordinator confirmed baseline saved and separate Git repository initialized. Read AGENTS.md. Original desktop source inspected read-only; no execution/import/database connection performed. No required component has been approved.

## Gate M1 - pending implementation

Developer proposal received: Django 5.2 LTS, Python 3.13, independent SQLite using IMMEDIATE transactions for writes, ORM/migrations, responsive server-rendered templates with progressive JavaScript, centralized en/hu/ar and RTL. Scope: authentication, roles, sessions, CSRF, throttling, localized shell and database protection.

Decision: APPROVE M1 foundation only (2026-11-29). Developer may begin M2. Final system approval remains pending and this gate may reopen on integration regressions.

Evidence independently executed using the new repository .venv, with TEMP/TMP and Python bytecode caches redirected inside the repository:

- `python manage.py test verification.test_foundation -v 2`: 12 passed, 13.575 seconds; anonymous/pharmacist restrictions, forged actor/role, CSRF, logout replay, password-change invalidation, disabled account session, throttle, demotion, password hashing/audit actor, redirect validation, localized document direction and security headers.
- `python manage.py test verification.test_browser_foundation -v 2`: 1 passed, 15.160 seconds; actual headless Edge/Playwright 1.65.2 against Django's isolated live test server; login/logout in en/hu/ar, user listing, pharmacist forbidden page, 1440x900/768x1024/390x844 layout overflow checks, no page exceptions.
- `python manage.py test core.tests -v 1`: developer suite independently rerun; 8 passed, 14.347 seconds, including database path guard subprocess tests.
- Screenshots saved locally under ignored verification/artifacts/m1-users-*.png. Visually inspected en-1440 and ar-390: readable form/table, no clipped text or overlap, RTL working.
- Fresh test databases applied initial migrations successfully. No desktop imports or runtime database used.

Scope reminders for later gates: account disabling/role changes/last-admin handling need administrative workflow coverage if exposed; current tests prove session behavior on database changes. Detailed localized validation feedback and complete user management remain subject to integrated review. M1 home is an account shell, not dashboard approval.

## Gate M2 - APPROVED

2026-11-29: APPROVE inventory milestone. Developer may begin M3. Reviewed Product/Batch schema, forms, inventory service/views, routes and rendered templates.

- `python manage.py test verification.test_inventory core.tests -v 1`: 25 passed (11 independent inventory plus 14 developer regression tests), 46.080 seconds. Stock excludes expired/archived batches and includes today; reasoned adjustments, before/after/actor audit, insufficient/invalid changes, injected audit-write failure rollback, pharmacist mutation denial, metadata-edit quantity/product tampering, exact-money validation, duplicates, archive stock guard/history preservation, escaped HTML and barcode/category filtering.
- `python manage.py test verification.test_browser_inventory -v 1`: 1 real Edge browser test passed, 8.266 seconds. Created product and batch, adjusted stock 10 to 8 with reason, verified stored quantity/audit afterwards, filtered expired batches, exercised product/batch/audit pages in all locales at 1440 and 390 widths. No page JavaScript errors or document-level overflow.
- Initial browser harness failed because Playwright's sync API runs an event loop and Django disallows synchronous ORM calls there. Fixed verifier harness to use browser-visible IDs and verify persistence after browser context exits; no application defect concealed.
- Visually inspected `m2-products-en-1440.png` and `m2-batches-ar-390.png`. Desktop columns align; Arabic RTL mobile table is contained in its horizontal scroll region. Evidence under ignored verification/artifacts/.
- Multi-user stock race and checkout integration remain mandatory M3 checks; M2 approval does not waive them. Archive preserves records rather than deleting history.
## Gate M3 - pending
## Gate M4 - pending
## Gate M5 - pending
## Gate M6 - pending

No final approval. No scope waived.
