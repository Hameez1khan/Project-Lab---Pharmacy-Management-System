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
## Gate M3 - APPROVED after two correction cycles

2026-11-29 first review: 9 independent sales-rule/file-backed concurrency tests passed in 8.883 seconds (`python manage.py test verification.test_sales --settings=verification.file_settings -v 2`, before price-display case added). Includes simultaneous competing sales, same-token duplicate checkout and excess concurrent refunds; all preserve stock/record invariants.

Rejection R3-1: POS product card displays raw selling_price while cart and checkout apply the active discount. Product 120.50 with 10% discount renders 120.50 instead of 108.45. `verification.test_sales.SalesAcceptanceTests.test_pos_card_shows_the_same_discounted_price_as_checkout` independently fails against /pos/. Fix by sharing authoritative pricing logic in list/cart/checkout; do not remove discount or weaken the assertion. Browser sale/refund/receipt verification still pending.

R3-1 corrected and independently retested: 11 rule/concurrency/browser tests passed in 19.230 seconds. Real pharmacist browser scanner lookup, 4-unit split FEFO/Rx sale for 433.80, receipt download, partial return 108.45, remaining original batches EARLY=1/LATE=3 verified; locale/responsive pages inspected.

Rejection R3-2: accepted product price 9999999999.99 and quantity 100000 creates a Sale total beyond DecimalField precision. It commits, then reading the Sale raises decimal.InvalidOperation, breaking receipt/history. Independent test `test_sale_total_cannot_exceed_database_money_precision` reproduces. It permits either explicit validation/rollback or exact readable storage; not silently persisted unreadable money. Gate remains REJECTED.

Final M3 decision 2026-11-29: APPROVE after corrections. `python manage.py test verification.test_sales verification.test_browser_sales core.tests --settings=verification.file_settings -v 1`: 31 tests passed in 53.729 seconds. Both rejection regressions remain asserted. File-backed concurrent requests independently tested; money guard validates per-line and cumulative amounts before mutation. Browser workflow re-executed after fixes. Visually inspected English POS desktop and Arabic prescriptions mobile screenshots; identifiers isolated, readable layout. Developer may begin M4. Full integration and final acceptance remain pending.
## Gate M4 - APPROVED after audit and visual corrections

2026-11-29: 8 independent purchasing rules/file-concurrency tests passed in 7.361 seconds; duplicate delivery race increases stock only once. Real browser test passed in 12.208 seconds: supplier creation, product purchase-cost autofill and line total, draft/pending/ordered, receipt 4+6, visible delivery notes, full receipt, edited recommendation creating draft, en/hu/ar desktop/mobile purchasing pages. Exact order-reference search and pharmacist endpoint denial also passed.

Rejection R4-1: order_saved audit captures header only while save_order deletes old lines. Editing 10 units at 65.25 to 5 units at 130.50 leaves total unchanged, losing before/after line evidence. `test_order_edit_audit_preserves_old_and_new_line_values` fails on missing lines in before/after snapshots. Preserve product, quantity and planned cost line snapshots transactionally. Requested calculation provenance has been added to reorder details and awaits final visual review. Gate held.

R4-1 fixed and retested: 34 combined independent purchasing/browser/developer tests passed in 55.850 seconds. Full line snapshots retained before replacement and after save.

Visual rejection R4-2: expanded Calculation inside narrow Suggested cell grows a single inventory recommendation row to roughly 530px, with large blank gaps in other columns. Inspected screenshot m4-purchasing-reorder-en-1440.png. Put detailed formula in a full-width expandable panel/row or accessible dialog so data columns remain scannable; verify actual browser again. Arabic mobile deliveries screenshot is readable. Gate still held for this UI correction.

R4-2 dialog correction: 11 independent purchasing/browser tests passed in 20.767 seconds. Actual modal leaves row height unchanged and Escape closes it. English screenshot fixed. Arabic modal still mixes mathematical expression direction with RTL labels, visibly reversing division order; request explicit isolated LTR math spans before approval.

Final M4 decision 2026-11-29: APPROVE. All four complete math expressions explicitly isolated LTR; real browser retest passed in 10.935 seconds, asserting four isolated spans, unchanged data-row height and Escape dismissal. Re-inspected Arabic mobile screenshot: division now reads 0 / 30 = 0,00 in the correct order, labels remain RTL. Earlier 34-test combined regression and 11-test purchasing/concurrency/browser rerun remain clean. R4-1/R4-2 resolved. Developer may begin M5.
## Gate M5 - pending

2026-11-29 early reporting checks: `python manage.py test verification.test_browser_reports verification.test_reporting -v 1`: 7 passed in 19.994 seconds. Real Edge chart uses actual sale 300 less refund 100, all 30 plotted values verified, hover tooltip exercised, ten report modes in en/hu/ar at mobile width, performance page, no JavaScript errors. Screenshot checks wait for chart animation/resize completion; an initial immediate-after-resize overflow assertion was a harness timing issue, not persistent application overflow.

`python manage.py test verification.test_workbook -v 2`: initial 6 independent tests passed in 11.204 seconds: full business-record roundtrip into fresh isolated target, relations remapped, inactive historical user with no password, duplicate skips, conflict rollback, malformed totals/relations/overreturns, formulas/future formats/unknown privileged fields, professional basic formatting and pharmacist denial.

Rejection R5-1: two additional malformed-workbook tests fail in 4.243 seconds. Import accepts prescription customer_identity `abcdefghi`, violating checkout's 9 ASCII digit rule. Import also accepts a Delivery with no order while its DeliveryLine remains linked to an order line, hiding that receipt from its PO history while retaining received quantities. Require atomic rejection and retain both regression tests. No M5 approval yet.

Early backup service test: 4 passed in 5.060 seconds with verification.file_settings. Exact restore preserves a safety copy of prior values, revokes sessions, retains passwords; malicious trigger/schema/no-admin uploads rejected; invalid/external/desktop/current-destination paths and pharmacist denied. Actual background/browser restore and semantic data validation still pending.

Rejection R5-2: synthetic desktop v1-v4 inventory adapter test fails repeat identical import with import_conflict; first import succeeds. Candidate decimal serialization likely differs from persisted two-place representation. Compare canonical values without suppressing genuine conflicts. Desktop compatibility remains explicitly inventory-only, never full history migration.

R5-1/R5-2 retest: 8 workbook tests and desktop adapter test pass within combined run. Backup semantic validation's dynamic read-only alias required a verifier-only test allowance constrained to `backup_*`, `file:...mode=ro`, and paths inside this repository; unrelated connection guards remain. Six backup tests then passed in 11.133 seconds, adding inconsistent-sale-total rejection and stale administrator recheck.

Three actual background worker tests passed in 0.613 seconds: export completion, owner/current-admin restrictions, bounded two-worker capacity and nonblocking submission, malformed-upload cleanup and safe errors. Two maintenance thread tests passed in 0.212 seconds: active readers drain, replacement excludes new readers, nested requests finish, requesting exclusive restore inside a request fails instead of deadlocking.

Independent benchmark `python manage.py test verification.test_benchmark --settings=verification.file_settings -v 1`: passed in 5.032 seconds. Windows 11/Python3.13.6, disposable SQLite, 1,000 products, 3,000 batches, 50 actual three-line/15-unit checkouts, stock 300,000 to 299,250 verified. Checkout average/median/max/p95 36.898/36.759/43.159/40.400 ms. Twenty HTTP samples each: barcode average29.440/p9527.023 ms; search average76.761/p9579.808 ms; receipt average21.201/p9522.552 ms. These are local service/Django HTTP processing, not human interaction or deployment-network benchmarks. Reproducible harness and ignored benchmark.json retained.
## Gate M6 - pending

No final approval. No scope waived.

## Gate M5 - APPROVED during coordinator continuity review

2026-11-29: The originally assigned developer and verifier both reached their service usage limit during M5. The existing verifier ledger and acceptance tests were preserved. The coordinator resumed only the unresolved M5 work and did not represent this approval as a new independent-agent decision.

- Corrected two actual browser defects found during continuity verification: a hidden `action` form field shadowed the browser form action property, sending job requests to `/reports/[object HTMLInputElement]`; uploaded workbooks were stored without a controlled `.xlsx` suffix and OpenPyXL rejected valid files. The product editor also restored the shared `form-panel` marker expected by the browser acceptance suite.
- `python manage.py test verification.test_reporting verification.test_browser_reports verification.test_workbook verification.test_desktop_import verification.test_backup verification.test_jobs verification.test_maintenance verification.test_benchmark verification.test_browser_data core.tests --settings=verification.file_settings -v 1`: 55 passed in 52.420 seconds.
- Browser verification covers export, idempotent merge, exact backup, report export, English/Arabic reports, restore with password confirmation, logout/re-login, and restored inventory. Existing workbook rejection, backup safety, job capacity, maintenance locking, reporting, chart, and benchmark tests remain included.
- Current reproducible local benchmark: 1,000 products, 3,000 batches, 50 three-line / 15-unit checkouts. Checkout average/median/max/p95: 14.138 / 14.085 / 15.432 / 15.245 ms. Barcode HTTP: 10.513 / 10.404 / 11.788 / 11.442 ms. Search HTTP: 26.953 / 26.929 / 28.053 / 27.441 ms. Receipt HTTP: 9.314 / 9.198 / 10.145 / 9.914 ms. These are local synthetic processing measurements, not human or network timing.
- M5 is functionally accepted by preserved verifier criteria plus coordinator continuity testing. Formal final independent-agent sign-off remains unavailable because both mandated agent sessions exhausted their service allowance; M6 remains pending.

## Gate M6 - coordinator integration evidence; independent final approval unavailable

2026-11-29: Final integration was resumed after both original dedicated agents exhausted their service allowance. The coordinator did not create replacement agents because the user required exactly two named agents. Therefore this is reproducible coordinator evidence, not a substitute claim of independent verifier approval.

- Added complete team-member operations: administrator role changes, activation/deactivation and password reset, backend authorization, final-active-administrator protection and audit records. Added a synthetic demonstration-data command that requires caller-selected credentials and never reads desktop records.
- `python manage.py test core.tests verification --settings=verification.file_settings -v 1`: 106 passed in 110.029 seconds. This includes all prior verifier suites, concurrency checks, browser workflows, backup/workbook negative cases, localization assertions and representative performance benchmarks.
- `python manage.py test verification.test_browser_foundation verification.test_browser_inventory verification.test_browser_sales verification.test_browser_purchasing verification.test_browser_reports verification.test_browser_data --settings=verification.file_settings -v 1`: 6 actual headless-Edge browser workflows passed in 39.079 seconds. They cover English/Hungarian/Arabic representative pages, desktop/mobile dimensions, checkout/returns, purchasing/reorder, chart/reporting and data management.
- Production-style local build completed with `collectstatic`; Waitress served the migrated isolated database on `127.0.0.1:8017` and `GET /login/` returned HTTP 200. This is a local-only smoke check, not an HTTPS deployment certification.
- Original desktop protection script passed after integration: original Git HEAD, branch, status and all 64 tracked baseline hashes remain unchanged. The pre-existing untracked desktop backup remains present.
- Remaining formal limitation: M6 has not been independently re-approved by the named verifier agent because both agent sessions are service-capacity exhausted. A future independent reviewer should rerun the commands above and inspect `verification/artifacts/` before representing the result as independently approved.
