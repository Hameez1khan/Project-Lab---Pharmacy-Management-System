# Independent acceptance matrix

Owner: khalis_dawa_verifier. Status: M1-M4 approved with evidence in APPROVALS.md; M5 in verification and M6 pending. No final system approval.

## Boundaries and evidence

- Original desktop repository is read-only. No desktop imports, execution, database connections, dependency operations or Git mutations.
- Use only synthetic identities and independent disposable databases under this repository. Reject any configuration that resolves into the desktop directory, including backup, restore and imported file paths.
- Coordinator confirmed baseline saved before this file was created. Final acceptance requires repeating its hashes and Git-status comparison.
- Developer owns application code and developer tests. Verifier owns verification/. Exactly two agents; no additional agents.
- Record test commands, exit status, observed behavior, findings and reviewed revision at each gate in APPROVALS.md. Reopen approved gates on regressions. No untested approval.
- Read desktop code as reference, but do not preserve known defects merely for parity.

## Source observations

Inspected source inventories, database/db.py FEFO and purchasing/reorder functions, reporting.py, inventory_audit.py, backup.py, workbook.py constants and backend test scenarios. Further source reading remains necessary where a parity question arises.

- FEFO sorts saleable batches by expiry and ID. Today is saleable; expired stock is excluded. Checkout takes BEGIN IMMEDIATE before allocation and guards deductions.
- Purchase costs are separate from selling prices; purchasing product defaults come from products.purchase_cost.
- Orders support draft, pending, ordered, partially_received, fully_received and cancelled. Receipt is distinct from ordering; standalone receiving exists.
- Product/batch history stores before/after values, actor, role, reason and timestamp.
- Purchasing uses demand, supplier lead time, safety days, minimum, usable stock and outstanding orders. Desktop report uses a different formula: web must unify it.
- Workbook v1-v4 support exists with hidden technical data, IDs/relations and transfer identity. Passwords are excluded. Exact database backup differs from merging workbook records.
- Source tests cover partial FEFO, stock rollback, returns, purchase lifecycle, excess/duplicate receipts, workbook conflicts, backup safety copy, metrics and localization. They are reference scenarios, not evidence that the web app works.

## Milestone gates

| Gate | Required behavior and desktop reference | Independent acceptance procedures |
|---|---|---|
| M1 Foundation and access | Independent DB/config, migrations, admin/pharmacist roles, login/logout/passwords, sessions, locale shell (db.py, login_window.py, settings.py) | Fresh setup/migrate; non-default hashed credentials; invalid login and throttle; CSRF denial on mutations; logout invalidation; unauthorized direct requests; role changes cannot be posted by pharmacist; secure local configuration; DB-path protection; actual login browser smoke in all locales |
| M2 Inventory | Product CRUD/search/category/manufacturer/form/barcode, purchase/selling price, minimum/Rx; batch CRUD/expiry/cost/adjustments and audit (product.py, batch_management.py) | Empty and populated lists; exact barcode match; unique/invalid values; nonnegative integer quantities/decimal money; real stock totals excluding expired; batch ties; edit conflict; required adjustment reason; actor and before/after snapshots; history-preserving delete behavior; admin restriction; browser forms/errors |
| M3 Sales | One POS item per product, barcode input, cart/quantity, authoritative price, payments, FEFO, identity/Rx, receipts/history/returns (pos.py, db.py, sales_history.py, prescriptions.py, returned_items.py) | Split 4 units across batches of 2 and 5 gives 0 and 3; expired/insufficient stock rejected; concurrent checkouts cannot oversell; repeated product lines and duplicate submit; negative/fractional quantities; forged price/identity; failure after writes rolls back sale/Rx/allocations/audit; partial/full/excess/concurrent returns; original batch restoration; original sale price refund; downloadable receipt; browser full sale and return |
| M4 Purchasing | Supplier CRUD/history/notes, order statuses/references/expected dates, editable draft/pending, actual receipt batch/cost, direct receiving, shared reorder (purchasing.py, db.py) | No stock increase on placing order; partial then complete receipt; reject excess, wrong supplier/product/order item, duplicate reference and concurrent duplicate receipt; cancel constraints; full rollback for one invalid line; cost and delivery notes visible; default cost from product; all 7/30/60/90 periods; no-sales/expired/refunds/outstanding/cancelled cases; supplier lead and safety; adjusted recommendation creates draft; report uses same service; browser order-to-receipt |
| M5 Data and insight | Dashboard real totals/trend/recent transactions/alerts, reports, Excel, backup, metrics (dashboard.py, reporting.py, workbook.py, backup.py, performance.py) | Independent expected sums and inclusive date bounds; zero-filled trend and returns on return date; low-stock/expiry-value/fast/slow/supplier reports; actual chart interactive; export/import round-trip with IDs/relations; identical import idempotent; conflicts rollback; documented desktop v1-v4 compatibility or explicit supported-version boundary; passwords absent; formula injection/oversized/malformed upload handling; exact backup restore with safety backup and integrity/foreign-key/schema validation; unauthorized operations denied; long tasks do not freeze UI; count/mean/median/max/p95 correctness and separate user/processing times; benchmark representative volumes |
| M6 Integrated acceptance | Complete parity, en/hu/ar, responsive browser UX, security, production and preservation | Fresh documented install; admin and pharmacist workflows across all modules; complete translation key/static scan plus real notification/form/receipt/report translations; Arabic RTL and bidi-safe barcodes; desktop/tablet/mobile screenshots; keyboard/focus/contrast/overflow; browser E2E + API/unit/component/migration suites; concurrent tests and benchmark; production build/start; no sensitive metrics/logs; review remaining issues; rerun source preservation checks |

## Cross-cutting rejection criteria

Reject a gate for missing required functionality, failed assertions, fabricated fixtures presented as operational records, unprotected endpoints, stock/money inconsistencies, insecure restoration/import, untranslated essential flows, or browser controls that do not work. Passing developer tests alone is insufficient. A missing test environment is recorded as an outstanding verification requirement, never approval.

Frontend component behavior must be tested even for server-rendered architecture: reusable tables/forms/modals, cart updates, locale switch and chart interactions. Production build may be static collection and deployment checks rather than a Node bundle, but must be reproducible.

## Final parity ledger

Approved within milestone scope: authentication/session foundation; products; batches; stock adjustments; POS; barcode; FEFO; prescriptions; sales/history/receipts; returns; suppliers; purchase orders; direct/partial receiving; reorder; transactional audit evidence. These remain subject to integration regression checks.

In verification: dashboard; summary reports; Excel; exact backup/restore; metrics/benchmarks. Early reporting/chart and workbook roundtrip tests pass; malformed-import findings remain open as R5-1.

Pending final coverage: complete user management; translation audit; responsive accessibility; security; fresh setup/migrations; production startup; functional parity integration; original-project preservation evidence from coordinator.
