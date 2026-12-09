# Khalis Dawa Web

**The browser-based companion to the Khalis Dawa Pharmacy Management System.**

A workspace for medicine catalogues, batch inventory, sales, prescription records, returns and supplier purchasing. This branch contains an independent Django application, not a browser wrapper around desktop code.

> A thesis project for demonstration and evaluation. Generated records are fictional. This is not a certified clinical system or a production-ready pharmacy deployment.

## Contents

- [Why a web companion?](#why-a-web-companion)
- [Guide for pharmacy staff](#guide-for-pharmacy-staff)
- [Desktop and web differences](#desktop-and-web-differences)
- [Developer setup](#developer-setup)
- [Demonstration data](#demonstration-data)
- [Architecture](#architecture)
- [Testing](#testing)
- [Deployment](#deployment)
- [Web limitations](#web-limitations)
- [Future improvements](#future-improvements)

## Why a web companion?

The desktop application provides an installed workstation experience. The web extension explores browser access to those workflows without installing the desktop application on every client.

- **Access:** a browser can connect to a suitably deployed server from different devices.
- **Updates:** interface updates can be delivered centrally, without redistributing desktop executables.
- **Flexible layouts:** responsive pages support different screen sizes and browser-based demonstrations.
- **Familiar workflows:** catalogue management, batch traceability, FEFO dispensing and returns remain recognizable to desktop users.
- **Thesis evaluation:** separate implementations allow comparison of desktop and browser-based interaction.

These are architectural motivations, not a claim that the included development server is ready for public access. Desktop and web use separate databases and do not synchronize automatically.

## Guide for pharmacy staff

### Workspaces

| Workspace | What it is used for |
| --- | --- |
| Dashboard | Sales summaries, recent transactions, stock warnings and inventory health. |
| Products | Medicine names, categories, barcodes, dosage forms, prices and minimum stock levels. |
| Batch inventory | Quantities, batch numbers, expiry dates, costs and audited stock adjustments. |
| Point of sale | Product search/category filtering, cart, batch-picking instructions and recorded payment. |
| Sales history | Transaction review, sale documents and eligible returns. |
| Prescriptions | Customer-linked prescription-product records and downloadable prescription documents. |
| Returns | Refunds linked to original sales and downloadable return documents. |
| Purchasing | Suppliers, purchase orders, direct/partial receiving and reorder suggestions. |
| Reports | Sales, refunds, inventory, expiry, movement and purchasing information; data exports. |
| Audit logs | Administrator review of recorded actions, users and timestamps. |
| Settings | Password management, including administrator-authorized changes for other users. |

English, Hungarian and Arabic interfaces are available, including right-to-left layouts. Currency is Hungarian forint, displayed as HUF or Ft. Available actions depend on the user's permissions.

### Make a sale

1. Open Point of sale. Search by medicine name or barcode, or select a category.
2. Add quantities to the cart. Expired batches cannot be dispensed.
3. When prescription products are included, enter the required customer name and nine-digit identity.
4. Review batch-picking instructions. **FEFO** means first expiry, first out: usable batches with the earliest expiry are allocated first.
5. Select the payment method and confirm. Stock and transaction records are updated; the interface returns to POS with access to the completed receipt.

Cash and card are recorded methods, not payment-terminal integrations. Sale, return and prescription documents are downloadable HTML suitable for browser printing.

### Receive stock and process returns

Use a **purchase order** when an order is recorded before delivery. Receive the delivered quantities against its lines, including partial deliveries.

Use **Receive without order** when goods arrive without an existing application order, such as a telephone purchase. Enter supplier, medicine, batch, expiry, quantity and cost directly. A matching active product/batch can be updated when its expiry matches; conflicting expiry dates are rejected rather than silently changing the existing batch.

To return items, open the original sale, choose Return items, enter eligible quantities and a reason, then confirm. Refunds use the recorded sale prices. The current policy allows returns within three days and applies batch eligibility checks.

### Understand reorder suggestions

| Term | Meaning |
| --- | --- |
| Minimum stock | Manually configured stock floor for a medicine. |
| Usable stock | Stock currently eligible for dispensing. |
| Outstanding | Units ordered but not yet received on relevant open orders, not money owed. |
| Average daily demand | Net units sold divided by the selected sales-history period. |
| Reorder point | Greater of minimum stock and estimated demand during supplier lead time plus safety days. |
| Target stock | Desired coverage after replenishment; currently includes the sales-period length as future coverage. |
| Suggested quantity | Target minus usable stock and outstanding units, with a minimum of zero. |

The selection checkbox chooses medicines for an order. Quantity is the amount you intend to order; it can differ from the suggestion.

### Accounts and data handling

There is no published default administrator password. Create your own account during installation. Administrators have management capabilities; pharmacists have restricted operational access enforced on the server. Password changes require validation, including a minimum of ten characters.

Exports and prescription documents may contain sensitive information. Keep them private. Database restore replaces the web database, creates a safety copy and ends the session. Preserve a backup before importing or restoring data.

## Desktop and web differences

| Area | Desktop application | Web application |
| --- | --- | --- |
| Interface | Native Python/PyQt windows and dialogs | Django pages with HTML, CSS and JavaScript |
| Access | Installed workstation application | Browser connected to a running web server |
| Runtime | Desktop environment or packaged executable | Python server; browser clients need no desktop runtime |
| Data | Desktop-owned local database | Independent SQLite database under `runtime/` |
| Updates | Update workstation installation | Update server application |
| Workflows | Catalogue, batches, POS, prescriptions, returns and purchasing | Corresponding workflows adapted to browser forms and pages |
| Documents | Desktop-generated documents | Downloadable/browser-printable HTML documents |
| Exchange | Desktop workbook formats | Validated workbook exchange, including supported desktop inventory imports |
| Connectivity | Local workstation operation | Browser must reach its server; localhost does not require public hosting |
| Synchronization | No automatic bridge to the web database | No automatic bridge to the desktop database |

Similar workflows do not imply identical screens, identifiers or complete feature parity.

**Repository branches:** [Desktop main](https://github.com/Hameez1khan/Project-Lab-Pharmacy-Management-System/tree/main) | [Desktop refinement](https://github.com/Hameez1khan/Project-Lab-Pharmacy-Management-System/tree/thesis-refinement) | [Web application](https://github.com/Hameez1khan/Project-Lab-Pharmacy-Management-System/tree/web-application).

## Developer setup

### Requirements

Git, Python **3.13** and a modern browser. Commands below use Windows PowerShell. The checked local environment uses Python 3.13.6. Installing the desktop project is not required.

[requirements.txt](requirements.txt) pins Django 5.2.19, openpyxl 3.1.5, Waitress 3.0.2 and python-barcode 0.16.1. There is no Node.js build step.

### Install and start

```powershell
git clone --branch web-application --single-branch https://github.com/Hameez1khan/Project-Lab-Pharmacy-Management-System.git KhalisDawa-Web
cd KhalisDawa-Web
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open [the login page](http://127.0.0.1:8000/login/) with your own credentials. Keep the server running. If port 8000 is occupied, use port 8001 in both the final command and browser URL.

The database and generated signing key are created under ignored `runtime/`. Cloning does not copy an existing installation's users, passwords or transactions.

### Configuration

Set variables in the process running Django; `.env` files are not automatically loaded.

| Variable | Default | Purpose |
| --- | --- | --- |
| `WEB_DEBUG` | `1` | Local development mode; explicitly set `0` for deployment. |
| `WEB_SECRET_KEY` | Generated `runtime/secret.key` | Optional signing-key override; keep secret and stable. |
| `WEB_DB_PATH` | `runtime/pharmacy.sqlite3` | Must resolve inside this web repository, outside the protected desktop reference. |
| `WEB_HTTPS` | `0` | Set to `1` behind HTTPS for secure session and CSRF cookies. |

Allowed hosts currently include localhost/test hosts only. The time zone is `Europe/Budapest`. Sessions have an eight-hour age and browser-close expiry. Review [config/settings.py](config/settings.py) before deployment. Its original workstation-specific desktop reference path is a protective exclusion, not a runtime dependency.

## Demonstration data

Optional commands populate a local thesis installation with fictional but realistic activity. They are development tools, not normal pharmacy operations. After migrations, use a dedicated demonstration administrator and replace the password placeholder:

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo --username demo_admin --password "<your-own-strong-password>" --with-sales
.\.venv\Scripts\python.exe manage.py populate_thesis
.\.venv\Scripts\python.exe manage.py populate_prescriptions
.\.venv\Scripts\python.exe manage.py populate_purchasing
```

The seed creates a catalogue and batches; initial sales are added only when no sales exist. Later commands add historical activity, prescription records and purchasing scenarios. They require an active administrator and contain duplicate guards. Population changes stock and reports, so preserve your backup. The seed does not reset existing account passwords. Password arguments can remain in shell history: never reuse a personal password here.

No populated database, customer records, generated exports or local credentials are included in this branch.

## Architecture

```text
config/                 Settings, routes and WSGI entry point
core/                   Models, forms, workflow services, views and localization
core/migrations/        Schema history
core/management/        Local setup and population commands
core/templatetags/       Shared formatting helpers
core/tests/             Application regression tests
templates/              Pages and printable documents
static/                 CSS, JavaScript and bundled assets
verification/           Browser tests and historical verification evidence
docs/                   Architecture notes
protection/             Historical desktop-preservation checks
runtime/                Local database, signing key and runtime files (ignored)
```

Shared services own business operations. Inventory mutations use transactions; the server validates permissions, quantities and totals. Monetary calculations use decimal values. Keep migrations in source control and use the central translation catalogue for new interface labels.

Contributors should test rejected as well as successful operations: unauthorized access, stock conflicts, partial returns and invalid imports. Never put real patient data into fixtures. Historical architecture and approval records describe their original milestones, not independent approval of every later change.

## Testing

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test core.tests --noinput
```

Focused browser regression tests require Playwright and Microsoft Edge installed locally:

```powershell
.\.venv\Scripts\python.exe -m pip install -r verification/requirements.txt
.\.venv\Scripts\python.exe manage.py test core.tests verification.test_browser_icons --noinput
```

Tests use disposable test databases. See [verification/README.md](verification/README.md) for historical procedures; some older browser scenarios reflect earlier screens. Historical approvals are not a current all-suite pass.

## Deployment

The included setup is for **localhost development and thesis demonstrations**. Do not publicly expose Django's development server.

Prepare static files:

```powershell
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

After configuring a reverse proxy, static serving, permitted hosts and HTTPS, run the WSGI application behind the proxy:

```powershell
$env:WEB_DEBUG = "0"
$env:WEB_HTTPS = "1"
.\.venv\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 config.wsgi:application
```

**This command alone is not a complete deployment.** Waitress does not serve collected static files. Configure the proxy to serve `staticfiles/` at `/static/`, terminate HTTPS and forward application requests. Keep databases, backups and secrets outside publicly served paths. Review deployment checks, host/CSRF configuration, backup recovery, logging and access controls before hosting.

## Web limitations

- **Thesis scope:** not certified for real pharmacy, clinical or regulatory use. Prescription recording does not verify prescriptions with a national service or assess clinical suitability.
- **Local-first configuration:** localhost hosts, development mode and SQLite require deployment review. High-concurrency, multi-branch production operation has not been established.
- **Separate data:** desktop and web do not share live users, stock or transactions. Manual desktop inventory import is not full transaction synchronization.
- **Basic forecasting:** demand estimates are historical averages, not seasonal models. Sales-history length also serves as target coverage; there is no separate coverage control yet.
- **Reporting distinctions:** purchasing movement labels use simple thresholds; fast/slow reports primarily rank products. Current inventory snapshots differ from date-filtered sales totals.
- **Recorded payments only:** no payment gateway, fiscal-device connection or electronic prescription integration.
- **Fixed policies:** currency and several return/discount rules are application-defined rather than fully configurable.
- **Consistency:** translations, document identifiers and older verification scenarios need further standardization. The remember-sign-in control does not override the fixed session policy.
- **Connectivity:** no offline browser mode; the client needs access to its server.
- **Operations:** managed monitoring, automated off-site backup scheduling and disaster recovery are not supplied.

## Future improvements

Proposed enhancements, not existing features:

1. **Deployment:** environment-based configuration, PostgreSQL evaluation, concurrency/load tests and recovery drills.
2. **Desktop/web exchange:** a versioned synchronization API with conflict handling and explicit data ownership, rather than a shared database file.
3. **Replenishment:** separate demand-history and coverage periods, clearer calculations and optional seasonal forecasting.
4. **Accessibility and consistency:** unified document identifiers, complete translations, keyboard/screen-reader testing and broader mobile verification.
5. **Purchasing:** supplier-specific catalogues/prices, delivery notifications and richer order tracking.
6. **Reporting:** clearer period boundaries, consistent movement classifications and configurable exports.
7. **Integrations:** evaluate payment terminals, fiscal requirements and electronic prescriptions with appropriate security/compliance review.
8. **Quality automation:** a maintained full browser suite and continuous integration for tests, migrations and dependency checks.

## Third-party assets

The interface uses [Lucide](https://lucide.dev/) icons and bundled Chart.js assets. License notices are retained under `static/lucide/` and `static/vendor/`. Review dependency and asset licenses before redistribution; this README does not grant a separate application-source license.
