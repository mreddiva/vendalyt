# Vendalyt

Track inventory. Understand profit. Sell smarter.

A local React/Vite + Flask/SQLAlchemy + PostgreSQL resale inventory and
profitability application for Purdue CS 348. All five Stage 2 development phases and the four Stage 3 implementation
phases are documented. Original Stage 1 examples are preserved in `archive/stage-1/`.

## Run it on this computer

From a terminal in the project folder:

```sh
python3 run.py
```

Open **http://127.0.0.1:5173**. The launcher uses `backend/.venv`, starts the
project-local PostgreSQL server if needed, verifies database access, and starts
Flask on port 5001 and Vite on port 5173. Wait for **Vendalyt is ready**.
Press **Ctrl+C once** to stop Flask and Vite. PostgreSQL stays running and data
remains saved. No dependency installation, database reset, or reseeding happens
at startup. Run the same command next time. If a port is occupied, stop the old
server first; the launcher will not terminate somebody else's process.

The dependencies, database, and `.env` already exist in this workspace.
The launcher supports the configured local cluster and can also use an already
running PostgreSQL database from DATABASE_URL. It does not initialize new clusters.

## Separate phase documentation

- [Phase 1: setup/schema](docs/phase-1-walkthrough.md)
- [Phase 2: inventory CRUD](docs/phase-2-walkthrough.md)
- [Phase 3: sales and financial calculations](docs/phase-3-walkthrough.md)
- [Phase 4: dashboard and filtered reports](docs/phase-4-walkthrough.md)
- [Phase 5: integration, launcher, and readiness](docs/phase-5-walkthrough.md)
- [Professor demo and interview preparation](docs/demo-guide.md)

Each walkthrough includes full numbered source, explanations, integration/data
flow, decisions, test evidence, and limitations. Phase 3/4 source snapshots under
`docs/phase-3/source` and `docs/phase-4/source` preserve the exact intermediate
versions; edit the active backend/frontend files, not those historical copies.

## Stage 3 documentation

- [Consolidated Stage 3 notes and rubric mapping](STAGE3_NOTES.md)
- [Phase 1: SQL injection](docs/stage3-phase1-security.md)
- [Phase 2: indexes](docs/stage3-phase2-indexes.md)
- [Phase 3: transactions/isolation](docs/stage3-phase3-transactions.md)
- [Phase 4: integration and documentation](docs/stage3-phase4-integration.md)

For an existing database, `init-db` does not add indexes to existing tables.
Install the Stage 3 indexes once (repeating this script is safe):

```sh
/opt/homebrew/opt/postgresql@17/bin/psql -h /private/tmp -p 5433 -d vendalyt -v ON_ERROR_STOP=1 --single-transaction -f backend/sql/stage3_indexes.sql
```

No reset or reseeding is required. New databases created from the current models
receive these indexes with table creation.

## First-time setup on another Mac

Prerequisites: Python 3.13, Node.js 22.12+ (22.23.3 tested), npm, PostgreSQL 17.
From the project root:

```sh
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend
npm ci
cd ..
brew install postgresql@17
/opt/homebrew/opt/postgresql@17/bin/initdb -D .pgdata --auth-local=trust --auth-host=reject --encoding=UTF8 --locale=C
/opt/homebrew/opt/postgresql@17/bin/pg_ctl -D .pgdata -l .pgdata/server.log -o "-p 5433 -k /private/tmp -h ''" start
/opt/homebrew/opt/postgresql@17/bin/createdb -h /private/tmp -p 5433 vendalyt
cp backend/.env.example backend/.env
backend/.venv/bin/flask --app backend.app:create_app init-db
backend/.venv/bin/flask --app backend.app:create_app seed
python3 run.py
```

**Skip creation steps for resources that already exist. Never reinitialize an
existing database cluster.** `init-db` creates missing tables but does not migrate
existing definitions. `.env` loads without overriding existing shell variables;
never commit credentials, `.env`, `.pgdata`, or dependency folders. This workspace
has a Git repository. No commit or publication was performed during Stage 3.

The local cluster listens only on a Unix socket, not TCP. Its trust authentication
is appropriate only for this single-user course setup: other local OS users may
connect. Shared environments need restricted roles and password authentication.

## Optional demo records

With PostgreSQL running, from the project root:

```sh
backend/.venv/bin/flask --app backend.app:create_app demo-data
```

Adds three representative sales (profitable sneakers, profitable clothing, and
a loss-making electronics sale) plus an unsold collectible. The default seed
also provides two unsold items. Fees are **illustrative configurable examples**,
not current marketplace fee schedules. Repeating the command preserves existing
item/sale edits and does not recreate a deleted sale on an existing demo item.
Deleting the whole demo item allows the command to recreate it later. Seed/demo
loading is explicit, not automatic on every launch.

## App workflow

- **Dashboard:** revenue, net realized profit, unsold inventory value, sold count,
  recent sales, average sale margin, and profit grouped by platform/category.
- **Inventory & Sales:** add/edit/delete purchases; record/edit/delete sales.
  Category and platform options come from PostgreSQL. Sold items cannot be
  deleted until their sale is explicitly deleted. Sale deletion restores unsold.
- **Analytics:** combine platform, category, and inclusive sale-date filters;
  Apply fetches a new report; Reset clears filters and reloads. Return here after
  an edit to see current PostgreSQL results. Empty results show zero totals.

## API contract

All endpoints use JSON; monetary/percentage outputs are two-decimal strings,
dates are YYYY-MM-DD, and IDs/counts are integers. Empty DELETE success is 204.

| Method | Endpoint | Success |
| --- | --- | --- |
| GET | /api/health | 200 connectivity status; 503 when unavailable |
| GET | /api/categories | 200 array of {id, name} |
| GET | /api/platforms | 200 array of {id, name, fee_percentage} |
| GET | /api/items | 200 inventory array, descending ID |
| POST | /api/items | 201 created item |
| PUT | /api/items/<id> | 200 updated item |
| DELETE | /api/items/<id> | 204 empty response |
| GET | /api/sales | 200 sales array, descending sale date/ID |
| POST | /api/sales | 201 created sale with calculated financials |
| PUT | /api/sales/<id> | 200 updated sale with financials |
| DELETE | /api/sales/<id> | 204 empty response |
| GET | /api/reports/profit | 200 {sales: [...], totals: {...}} |
| GET | /api/reports/summary | 200 dashboard totals, recent_sales, by_platform, by_category |

POST/PUT require Content-Type: application/json and exactly their editable fields:

```json
{"name":"Example sneakers","category_id":3,"purchase_price":"100.00","purchase_date":"2026-11-01","condition":"Used - good"}
```

```json
{"item_id":1,"platform_id":1,"sale_price":"160.00","shipping_cost":"10.00","sale_date":"2026-11-02"}
```

Use real lookup/item IDs. PUT requires the full editable representation. Item
name/condition are trimmed, nonblank text with maximum lengths 160/80. IDs must
be positive JSON integers. Money must be finite, nonnegative, at most 99999999.99,
and have at most two decimal places; price strings are preferred. Dates must be
real calendar dates. A sale cannot precede purchase; editing purchase date cannot
move it after an existing sale. A sale's item cannot be reassigned; delete and
record the correct sale instead. Duplicate sales return 409.

Sale creation snapshots the platform's current fee. Editing on the same platform
preserves the snapshot even if its default changes. Selecting another platform
snapshots that platform's current default. Client-supplied fee overrides are
rejected. Item output includes category_name and derived status; sale output
includes item/category/platform names, purchase price, fee percentage, platform
fee, net profit, and margin. Reports use current item purchase costs/categories.

Profit report query parameters: platform_id, category_id, start_date, end_date.
All are optional and combined with AND. Dates filter sale_date inclusively.
Repeated/unknown parameters, invalid IDs/dates, and reversed ranges return 400.
Valid nonexistent filter IDs return an empty result.

Errors use {"error":"message"}: 400 validation/JSON, 415 content type, 404
missing records, 409 related-record conflict, 503 database failure. Failed writes
roll back and expose no SQL parameters or connection credentials. HTTP errors
retain their status and headers. React handles non-JSON/network failures too.

## Financial definitions and schema

Four tables: categories, platforms, items, sales. Each has an integer primary key;
required foreign keys use RESTRICT. Category/platform names are unique; the
unique sales.item_id enforces at most one sale per item. No cascade deletion
removes history. NUMERIC(10,2) stores money; NUMERIC(5,2) stores 0–100% fees.

- Fee = sale price × saved fee percentage / 100, rounded per sale to cents with
  ROUND_HALF_UP. PostgreSQL NUMERIC ROUND agrees with Python Decimal here.
- Net profit = sale price − purchase price − rounded fee − shipping.
- Sale margin = profit / sale price × 100, rounded to two decimals; zero price → 0%.
- Revenue, fees, purchase costs, shipping, and realized profit sum completed
  sales only. Unsold purchases are never treated as realized losses.
- Report margin = total net profit / total revenue × 100; zero revenue → 0%.
- Average sale margin = arithmetic mean of displayed per-sale margins, rounded
  to two decimals. It is different from revenue-weighted report margin.
- Unsold inventory value = sum of purchase prices for items without a sale.
- Sold count counts sales/unique sold items; total/unsold counts count items.

## Tests

From the root, with PostgreSQL running:

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -v
backend/.venv/bin/python -m pip check
cd frontend
npm run build
npm run lint
```

Final Stage 3 verification: 37 backend tests and both Chrome workflows passed; a clean npm ci and the build/lint
checks passed with the locked Vite 8.2.2 dependencies. Most tests create
random PostgreSQL schemas inside transactions and roll them back. The four
Stage 3 transaction tests instead commit fixtures in private schemas to test
independent connections, then remove those schemas. Route-test
commits release savepoints inside the uncommitted outer transaction. They do
not reset existing inventory. Independent-connection browser tests verify real
commit/persistence beyond those transaction-isolated unit/integration tests.

Optional Chrome tests (both application servers must be running):

```sh
npm install --prefix /private/tmp/vendalyt-qa --no-package-lock --no-audit --no-fund playwright
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/inventory.browser.cjs
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/workflow.browser.cjs
```

Playwright is test-only tooling outside the app. Tests use installed Google
Chrome, real CRUD/report APIs, and their own uniquely named records; cleanup
deletes those test records. The inventory error scenario deliberately mocks a
503. The full workflow checks $34 → $70 report changes using a platform with a
10% example default. Other browsers are not certified by this test.

## Manual operation and troubleshooting

Separate-server alternative: run Flask with
`backend/.venv/bin/flask --app backend.app:create_app run --port 5001`, then run
`npm run dev -- --host 127.0.0.1 --port 5173 --strictPort` inside frontend.

- Missing dependencies: repeat the venv/pip or frontend npm ci steps as needed.
- PostgreSQL unavailable: inspect .pgdata/server.log, DATABASE_URL, and pg_ctl
  status. In Codex's sandbox a process-status/socket check may need native approval.
- Port in use: stop the old terminal's server with Ctrl+C and retry.
- Vite serves the page but requests fail: Flask must run on port 5001.
- Static dist deployment: configure a reverse proxy for /api; Vite's development
  proxy does not ship inside the build. No external deployment is configured.
- Launcher stops Flask/Vite but deliberately leaves the database running. To stop
  PostgreSQL explicitly: `/opt/homebrew/opt/postgresql@17/bin/pg_ctl -D .pgdata stop`.

See the [Stage 3 submission checklist](docs/stage3-submission-checklist.md) for the
exact screenshot-rubric cross-check, every-index query mapping, and remaining
recording/code-access submission steps.
