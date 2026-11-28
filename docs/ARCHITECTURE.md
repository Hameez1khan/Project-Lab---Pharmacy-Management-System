# Architecture and sequential gates

## Reference inspection

Read desktop database/db.py business functions/schema, backup.py, workbook.py, backend tests and page inventory without executing desktop code or opening its live database. Existing rules include guarded FEFO inside BEGIN IMMEDIATE, split batch consumption, prescription identity, three-day returns to original non-expired batch allocations, supplier receiving/order states, reorder calculations and workbooks v1-v4 without passwords. Reporting and Purchasing have inconsistent reorder expressions; the web service will have one shared calculation.

## Selection

Python 3.13 + Django 5.2 LTS; Django ORM/migrations, secure server sessions, CSRF, validated forms and server-rendered HTML enhanced with JavaScript where useful. No frontend framework needed for transactional tables/forms; one same-origin application avoids extra authentication/CORS complexity. Central three-language catalog, logical CSS properties and locale-aware formatting. SQLite is independent and local, with IMMEDIATE short write transactions and guarded quantity changes. PostgreSQL is a future scale-out option, not a requirement for local operation. Decimal monetary fields will replace floating-point arithmetic. Separate services own atomic business workflows; views never trust client totals or roles.

Official compatibility checks: https://docs.djangoproject.com/en/5.2/releases/5.2/ and https://docs.djangoproject.com/en/5.2/ref/databases/ . Python 3.13 supported, 5.2 LTS security support at least three years; SQLite transaction_mode IMMEDIATE documented. Installed Django 5.2.19, openpyxl 3.1.5, Waitress 3.0.2 in repository-local venv. No external network dependencies in application pages.

## Approval gates

1. Foundation/auth/isolated database/localization shell. Verify login, roles, CSRF, password/session lifecycle, throttle, migrations, paths, browser smoke.
2. Catalog/batches/adjustments/audit. Verify CRUD, validation, expired-stock exclusion and responsive translated tables/forms.
3. POS/FEFO/receipts/prescriptions/returns. Verify full browser sale and refund, concurrent checkout, rollback, batch traceability and authoritative prices.
4. Suppliers/purchase orders/direct and partial receiving/shared reorder. Verify state transitions, duplicate/excess receipt rejection, demand calculation and draft conversion.
5. Dashboard/reports/workbook exchange/backups/performance. Verify actual-data charts, workbook round trips/conflicts, safe restore, statistics and benchmarks.
6. Whole-system security/i18n/responsive/accessibility/build/regression. Verify en/hu/ar desktop/mobile, full workflows and original desktop preservation.

No next gate implementation begins before independent verifier approval. Coordinator protection/ and verifier verification/ are not implementation-owned. No real credentials/patient data copied; synthetic fixtures only in designated tests/demo environments.
