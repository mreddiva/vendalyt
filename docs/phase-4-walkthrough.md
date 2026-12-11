## PHASE 4 COMPLETE — Dashboard, Analytics, and Filtering

### 1. What was implemented

Added PostgreSQL aggregate reports, combined inclusive filters, dashboard metrics/recent/grouped sales, Analytics Apply/Reset, hash navigation, and responsive metric/filter layouts.

### 2. Files created or modified

- `backend/routes/reports.py` — PostgreSQL-backed report blueprint registered in app.py and fetched by Dashboard/Analytics. Imports the existing sale serializer so report rows and sales UI use identical Decimal calculations.
- `backend/app.py` — Application factory used by Flask CLI, tests, and run.py. Registers inventory/lookup/sales (and later report) blueprints; shared error handling and explicit setup commands prevent startup data resets.
- `backend/tests/test_reports.py` — Report integration tests reuse the isolated PostgreSQL fixture; no application/user tables are reset.
- `frontend/src/App.jsx` — Root component imported by unchanged main.jsx. Uses lightweight hash navigation to mount Dashboard, Inventory, or Analytics without a routing dependency.
- `frontend/src/pages/Dashboard.jsx` — Dashboard page mounted by App hash navigation. Fetches summary JSON through api.js and displays MetricCards, recent sales, and lookup-grouped profits.
- `frontend/src/pages/Analytics.jsx` — Analytics page mounts fresh when selected. Holds draft/applied filters separately, fetches reports/lookups through api.js, and renders database rows/totals.
- `frontend/src/components/ReportFilters.jsx` — Controlled filter form owned by Analytics. Props provide draft values, fetched lookups, request state, and change/apply/reset callbacks.
- `frontend/src/components/MetricCards.jsx` — Small reusable display component used by Dashboard and Analytics. Receives an array of [label,value] pairs; has no effects/state/API logic.
- `frontend/src/index.css` — Documentation and user instructions.
- `docs/phase-4-walkthrough.md` — this numbered source/report document.
- `docs/phase-4/source/` — immutable teaching copies of the source at this phase boundary; not imported or executed by the live app.

### 3. Complete line-by-line code walkthrough

The full contents are shown below. Line references apply to each listing, not to
this Markdown document. Blank lines separate sections; closing braces/tags finish
the enclosing structure. Each explanation covers the exact identified lines.

#### backend/routes/reports.py

PostgreSQL-backed report blueprint registered in app.py and fetched by Dashboard/Analytics. Imports the existing sale serializer so report rows and sales UI use identical Decimal calculations.

```text
  1 | from decimal import Decimal
  2 | 
  3 | from flask import Blueprint, abort, jsonify, request
  4 | from sqlalchemy import case, func
  5 | from sqlalchemy.orm import joinedload
  6 | 
  7 | from backend.finance import HUNDRED, money
  8 | from backend.models import Category, Item, Platform, Sale, db
  9 | from backend.routes.sales import serialize_sale
 10 | from backend.validation import date_value, record_id
 11 | 
 12 | 
 13 | reports = Blueprint("reports", __name__, url_prefix="/api/reports")
 14 | fee_sql = func.round(Sale.sale_price * Sale.fee_percentage / HUNDRED, 2)
 15 | profit_sql = Sale.sale_price - Item.purchase_price - fee_sql - Sale.shipping_cost
 16 | margin_sql = case((Sale.sale_price == 0, Decimal("0")), else_=func.round(profit_sql / Sale.sale_price * HUNDRED, 2))
 17 | 
 18 | 
 19 | def report_conditions():
 20 |     allowed = {"platform_id", "category_id", "start_date", "end_date"}
 21 |     if set(request.args) - allowed or any(len(request.args.getlist(key)) != 1 for key in request.args):
 22 |         abort(400, description="Use only one value each for platform_id, category_id, start_date, and end_date.")
 23 |     conditions = []
 24 |     for field, column in (("platform_id", Sale.platform_id), ("category_id", Item.category_id)):
 25 |         if field in request.args:
 26 |             raw = request.args[field]
 27 |             if not raw.isascii() or not raw.isdigit() or len(raw) > 10:
 28 |                 abort(400, description=f"{field} must be a positive integer.")
 29 |             conditions.append(column == record_id(int(raw), field))
 30 |     start = date_value(request.args["start_date"], "start_date") if "start_date" in request.args else None
 31 |     end = date_value(request.args["end_date"], "end_date") if "end_date" in request.args else None
 32 |     if start and end and start > end:
 33 |         abort(400, description="start_date must be on or before end_date.")
 34 |     if start:
 35 |         conditions.append(Sale.sale_date >= start)
 36 |     if end:
 37 |         conditions.append(Sale.sale_date <= end)
 38 |     return conditions
 39 | 
 40 | 
 41 | def financial_totals(conditions):
 42 |     query = db.select(
 43 |         func.count(Sale.id).label("sold_items"),
 44 |         func.coalesce(func.sum(Sale.sale_price), 0).label("revenue"),
 45 |         func.coalesce(func.sum(fee_sql), 0).label("platform_fees"),
 46 |         func.coalesce(func.sum(Item.purchase_price), 0).label("purchase_costs"),
 47 |         func.coalesce(func.sum(Sale.shipping_cost), 0).label("shipping_costs"),
 48 |         func.coalesce(func.sum(profit_sql), 0).label("net_profit"),
 49 |         func.coalesce(func.avg(margin_sql), 0).label("average_profit_margin"),
 50 |     ).select_from(Sale).join(Item).where(*conditions)
 51 |     row = db.session.execute(query).one()._mapping
 52 |     result = {key: money(value) for key, value in row.items() if key != "sold_items"}
 53 |     result["sold_items"] = row["sold_items"]
 54 |     result["profit_margin"] = money(row["net_profit"] / row["revenue"] * HUNDRED if row["revenue"] else Decimal("0"))
 55 |     return result
 56 | 
 57 | 
 58 | def sales_query(conditions):
 59 |     return db.select(Sale).join(Item).where(*conditions).options(
 60 |         joinedload(Sale.item).joinedload(Item.category), joinedload(Sale.platform),
 61 |     ).order_by(Sale.sale_date.desc(), Sale.id.desc())
 62 | 
 63 | 
 64 | @reports.get("/profit")
 65 | def profit_report():
 66 |     conditions = report_conditions()
 67 |     rows = db.session.scalars(sales_query(conditions)).all()
 68 |     return jsonify(sales=[serialize_sale(sale) for sale in rows], totals=financial_totals(conditions))
 69 | 
 70 | 
 71 | def grouped_profit(model, foreign_key):
 72 |     query = db.select(model.id, model.name, func.count(Sale.id).label("sold_items"),
 73 |                       func.sum(Sale.sale_price).label("revenue"), func.sum(profit_sql).label("net_profit"))
 74 |     query = query.select_from(Sale).join(Item).join(model, model.id == foreign_key).group_by(model.id, model.name).order_by(model.name)
 75 |     return [{"id": row.id, "name": row.name, "sold_items": row.sold_items,
 76 |              "revenue": money(row.revenue), "net_profit": money(row.net_profit)} for row in db.session.execute(query)]
 77 | 
 78 | 
 79 | @reports.get("/summary")
 80 | def summary_report():
 81 |     totals = financial_totals([])
 82 |     inventory = db.session.execute(db.select(
 83 |         func.count(Item.id).label("total_items"),
 84 |         func.count(Item.id).filter(~Item.sale.has()).label("unsold_items"),
 85 |         func.coalesce(func.sum(Item.purchase_price).filter(~Item.sale.has()), 0).label("unsold_inventory_value"),
 86 |     )).one()
 87 |     totals.update(total_items=inventory.total_items, unsold_items=inventory.unsold_items,
 88 |                   unsold_inventory_value=money(inventory.unsold_inventory_value))
 89 |     recent = db.session.scalars(sales_query([]).limit(5)).all()
 90 |     return jsonify(**totals, recent_sales=[serialize_sale(sale) for sale in recent],
 91 |                    by_platform=grouped_profit(Platform, Sale.platform_id), by_category=grouped_profit(Category, Item.category_id))
```

- Lines 1–12: Import exact numeric values, Flask request/error/JSON/blueprints, SQL aggregation/case functions, eager loading, shared finance constants, models, sale serialization, and validators.
- Lines 13–18: Create /api/reports. Define numeric SQL expressions: round each fee to cents before subtraction; compute net profit from current item cost; compute a rounded per-sale margin with CASE to avoid division by zero.
- Lines 19–22: Declare the four allowed filters and reject unknown/repeated parameters with HTTP 400.
- Lines 23–29: Build parameterized WHERE conditions. Validate optional platform/category strings as bounded ASCII integer IDs and compare actual Sale/Item columns to those values.
- Lines 30–40: Parse optional start/end dates and reject reversed ranges. Add inclusive sale_date comparisons when supplied, then return all conditions to be combined with AND.
- Lines 41–50: Start a SELECT containing sold count and COALESCE(SUM(...),0) for revenue, per-sale rounded fees, sold purchase costs, shipping, and profit. AVG averages displayed per-sale margins. Join sales to their items once and apply the same filters.
- Lines 51–57: Execute the aggregate query and read its named values. Format monetary/percentage outputs, preserve an integer count, and compute overall margin from total profit/revenue with safe zero handling.
- Lines 58–63: Build the filtered sale-row query with item join, eager-loaded related records, and descending date/ID ordering.
- Lines 64–70: Validate filters once, fetch matching stored sales, and return serialized rows plus independently database-aggregated totals for the same conditions.
- Lines 71–78: GROUP BY the selected lookup ID/name and aggregate sale count, revenue, and the same per-sale profit expression. Explicit joins avoid accidental Cartesian products; return formatted group rows.
- Lines 79–86: Compute unfiltered realized totals, count all items/unsold items, and sum only unsold purchase prices using NOT EXISTS via Item.sale.has. COALESCE handles an empty inventory.
- Lines 87–91: Add inventory counts/value, fetch the five most recent sales, and return totals plus recent_sales and platform/category grouped breakdowns. No unsold costs enter realized profit.

#### backend/app.py

Application factory used by Flask CLI, tests, and run.py. Registers inventory/lookup/sales (and later report) blueprints; shared error handling and explicit setup commands prevent startup data resets.

```text
  1 | import os
  2 | from pathlib import Path
  3 | 
  4 | import click
  5 | from dotenv import load_dotenv
  6 | from flask import Flask, jsonify
  7 | from sqlalchemy import text
  8 | from sqlalchemy.engine import make_url
  9 | from sqlalchemy.exc import IntegrityError, SQLAlchemyError
 10 | from werkzeug.exceptions import HTTPException
 11 | 
 12 | from backend.models import db
 13 | 
 14 | 
 15 | def create_app(config=None):
 16 |     load_dotenv(Path(__file__).with_name(".env"))
 17 |     app = Flask(__name__)
 18 |     app.config.update(SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL"), SQLALCHEMY_TRACK_MODIFICATIONS=False)
 19 |     app.config.update(config or {})
 20 |     uri = app.config["SQLALCHEMY_DATABASE_URI"]
 21 |     if not uri or make_url(uri).drivername != "postgresql+psycopg":
 22 |         raise RuntimeError("Set DATABASE_URL to a postgresql+psycopg connection URL.")
 23 |     app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True, "connect_args": {"connect_timeout": 5}}
 24 |     db.init_app(app)
 25 |     from backend.routes.items import items
 26 |     from backend.routes.lookups import lookups
 27 |     from backend.routes.sales import sales
 28 |     from backend.routes.reports import reports
 29 |     app.register_blueprint(reports)
 30 |     app.register_blueprint(sales)
 31 |     app.register_blueprint(items)
 32 |     app.register_blueprint(lookups)
 33 | 
 34 |     @app.errorhandler(HTTPException)
 35 |     def http_error(error):
 36 |         response = error.get_response()
 37 |         response.data = app.json.dumps({"error": error.description})
 38 |         response.content_type = "application/json"
 39 |         return response
 40 | 
 41 |     @app.errorhandler(IntegrityError)
 42 |     def integrity_error(error):
 43 |         db.session.rollback()
 44 |         return jsonify(error="The change conflicts with related records. Refresh and try again."), 409
 45 | 
 46 |     @app.errorhandler(SQLAlchemyError)
 47 |     def database_error(error):
 48 |         db.session.rollback()
 49 |         return jsonify(error="The database is unavailable. Please try again."), 503
 50 | 
 51 |     @app.get("/api/health")
 52 |     def health():
 53 |         try:
 54 |             db.session.execute(text("SELECT 1"))
 55 |             return jsonify(status="ok", database="connected")
 56 |         except SQLAlchemyError:
 57 |             db.session.rollback()
 58 |             return jsonify(status="unavailable", database="unavailable"), 503
 59 | 
 60 |     @app.cli.command("init-db")
 61 |     def init_db():
 62 |         """Create missing tables without deleting existing records."""
 63 |         try:
 64 |             db.create_all()
 65 |         except SQLAlchemyError:
 66 |             raise click.ClickException("Database initialization failed; check your local configuration.") from None
 67 |         click.echo("Database tables initialized; existing records preserved.")
 68 | 
 69 |     @app.cli.command("seed")
 70 |     def seed_command():
 71 |         """Insert missing sample records in one transaction."""
 72 |         from backend.seed import seed_data
 73 |         try:
 74 |             seed_data()
 75 |         except SQLAlchemyError:
 76 |             db.session.rollback()
 77 |             raise click.ClickException("Seeding failed; no seed changes were committed.") from None
 78 |         click.echo("Sample data ready. Platform fees are illustrative only.")
 79 | 
 80 |     return app
```

- Lines 1–14: Import environment/path tools, Click, dotenv, Flask/JSON, safe SQL text/URL parsing, SQLAlchemy exception types, HTTP exceptions, and the shared models.db extension.
- Lines 15–19: Define the factory with optional test overrides. Load backend/.env without replacing shell values, create Flask, configure the database URI and disabled modification signals, and apply explicit overrides.
- Lines 20–24: Check the effective URI uses PostgreSQL/psycopg, set pool health checks/five-second connection timeout, and initialize the shared db extension.
- Lines 25–33: Import each blueprint and register it on this concrete application. Imports use the real project modules; no placeholder route is installed. The Phase 3 snapshot has sales/items/lookups, Phase 4 adds reports, and Phase 5 adds a CLI below.
- Lines 34–40: Preserve HTTP status and headers from the original HTTP error, replace the body with an error JSON object, set JSON content type, and return it.
- Lines 41–45: Roll back a constraint-conflicting database write and return safe HTTP 409 JSON without driver SQL/parameters.
- Lines 46–50: Roll back other database failures and return generic HTTP 503 JSON; the more specific integrity handler takes precedence.
- Lines 51–59: Health route executes SELECT 1 through PostgreSQL, returns connected JSON on success, and rolls back/returns generic 503 unavailable JSON on database failure.
- Lines 60–68: Explicit initialization CLI: create missing tables from metadata, preserve existing records, convert database failures to a safe Click error, and print success only on completion.
- Lines 69–79: Explicit sample seed CLI: lazily import seed_data, run it, roll back database failures with a safe message, and print the illustrative-fee reminder. It is never called automatically on ordinary startup.
- Lines 80–80: Return the fully configured app; ordinary startup does not call any seed/demo CLI.

#### backend/tests/test_reports.py

Report integration tests reuse the isolated PostgreSQL fixture; no application/user tables are reset.

```text
  1 | import unittest
  2 | from decimal import Decimal
  3 | 
  4 | import test_items
  5 | from backend.models import Category, Platform, db
  6 | 
  7 | 
  8 | class ReportTests(unittest.TestCase):
  9 |     setUp = test_items.InventoryTests.setUp
 10 |     tearDown = test_items.InventoryTests.tearDown
 11 | 
 12 |     def prepare(self):
 13 |         category = Category(name="Second category")
 14 |         a = Platform(name="Platform A", fee_percentage=Decimal("10"))
 15 |         b = Platform(name="Platform B", fee_percentage=Decimal("0"))
 16 |         db.session.add_all([category, a, b])
 17 |         db.session.commit()
 18 |         first = self.client.post("/api/items", json=self.payload | {"purchase_price": "100.00"}).json
 19 |         second = self.client.post("/api/items", json=self.payload | {"name": "Second", "category_id": category.id, "purchase_price": "20.00"}).json
 20 |         self.client.post("/api/items", json=self.payload | {"name": "Unsold", "purchase_price": "50.00"})
 21 |         body = dict(item_id=first["id"], platform_id=a.id, sale_price="160", shipping_cost="10", sale_date="2026-11-02")
 22 |         sale = self.client.post("/api/sales", json=body).json
 23 |         self.client.post("/api/sales", json=dict(item_id=second["id"], platform_id=b.id, sale_price="40", shipping_cost="5", sale_date="2026-11-03"))
 24 |         return body, sale, category.id, b.id
 25 | 
 26 |     def test_totals_summary_and_no_double_counting(self):
 27 |         self.prepare()
 28 |         report = self.client.get("/api/reports/profit").json
 29 |         totals = report["totals"]
 30 |         self.assertEqual((totals["revenue"], totals["platform_fees"], totals["purchase_costs"], totals["shipping_costs"], totals["net_profit"]), ("200.00", "16.00", "120.00", "15.00", "49.00"))
 31 |         self.assertEqual((totals["profit_margin"], totals["average_profit_margin"]), ("24.50", "29.38"))
 32 |         self.assertEqual(sum(Decimal(sale["net_profit"]) for sale in report["sales"]), Decimal(totals["net_profit"]))
 33 |         summary = self.client.get("/api/reports/summary").json
 34 |         self.assertEqual((summary["total_items"], summary["sold_items"], summary["unsold_items"], summary["unsold_inventory_value"]), (3, 2, 1, "50.00"))
 35 |         self.assertEqual(sum(Decimal(row["net_profit"]) for row in summary["by_platform"]), Decimal("49"))
 36 |         self.assertEqual(sum(Decimal(row["net_profit"]) for row in summary["by_category"]), Decimal("49"))
 37 |         self.assertEqual(len(summary["recent_sales"]), 2)
 38 | 
 39 |     def test_independent_combined_inclusive_and_empty_filters(self):
 40 |         body, sale, category, platform = self.prepare()
 41 |         for query in (f'platform_id={body["platform_id"]}', f'category_id={self.category_id}', 'start_date=2026-11-02&end_date=2026-11-02', 'end_date=2026-11-02'):
 42 |             with self.subTest(query=query):
 43 |                 self.assertEqual(self.client.get('/api/reports/profit?' + query).json["totals"]["net_profit"], "34.00")
 44 |         query = f'platform_id={platform}&category_id={category}&start_date=2026-11-03&end_date=2026-11-03'
 45 |         self.assertEqual(self.client.get('/api/reports/profit?' + query).json["totals"]["net_profit"], "15.00")
 46 |         self.assertEqual(self.client.get('/api/reports/profit?start_date=2026-11-03').json["totals"]["sold_items"], 1)
 47 |         for query in ('start_date=2026-12-01', 'platform_id=2147483647', f'platform_id={platform}&category_id={self.category_id}'):
 48 |             report = self.client.get('/api/reports/profit?' + query).json
 49 |             self.assertEqual(report["sales"], [])
 50 |             self.assertEqual(report["totals"]["net_profit"], "0.00")
 51 | 
 52 |     def test_reports_change_after_mutations(self):
 53 |         body, sale, _, _ = self.prepare()
 54 |         self.client.put(f'/api/sales/{sale["id"]}', json=body | {"sale_price": "200"})
 55 |         self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "85.00")
 56 |         self.client.put(f'/api/items/{body["item_id"]}', json=self.payload | {"purchase_price": "110.00"})
 57 |         self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "75.00")
 58 |         self.client.delete(f'/api/sales/{sale["id"]}')
 59 |         self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "15.00")
 60 |         self.assertEqual(self.client.get('/api/reports/summary').json["unsold_inventory_value"], "160.00")
 61 |         self.client.post('/api/sales', json=body)
 62 |         self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "39.00")
 63 | 
 64 |     def test_invalid_filters(self):
 65 |         for query in ('platform_id=abc', 'category_id=0', 'platform_id=-1', 'start_date=2026-02-30', 'end_date=invalid', 'start_date=2026-11-03&end_date=2026-11-01', 'unknown=1', 'platform_id=1&platform_id=2'):
 66 |             with self.subTest(query=query):
 67 |                 response = self.client.get('/api/reports/profit?' + query)
 68 |                 self.assertEqual(response.status_code, 400)
 69 |                 self.assertIn('error', response.json)
 70 | 
 71 |     def test_empty_and_rounding_reconciliation(self):
 72 |         summary = self.client.get('/api/reports/summary').json
 73 |         self.assertEqual((summary['revenue'], summary['profit_margin'], summary['unsold_inventory_value']), ('0.00', '0.00', '0.00'))
 74 |         body, sale, _, _ = self.prepare()
 75 |         response = self.client.put(f'/api/sales/{sale["id"]}', json=body | {'sale_price': '0.05', 'shipping_cost': '0'})
 76 |         report = self.client.get(f'/api/reports/profit?platform_id={body["platform_id"]}').json
 77 |         self.assertEqual(report['totals']['platform_fees'], '0.01')
 78 |         self.assertEqual(report['totals']['net_profit'], response.json['net_profit'])
 79 |         self.assertEqual(report['totals']['profit_margin'], response.json['profit_margin'])
 80 |         self.client.put(f'/api/sales/{sale["id"]}', json=body | {'sale_price': '0', 'shipping_cost': '0'})
 81 |         report = self.client.get(f'/api/reports/profit?platform_id={body["platform_id"]}').json
 82 |         self.assertEqual((report['totals']['profit_margin'], report['totals']['average_profit_margin']), ('0.00', '0.00'))
```

- Lines 1–7: Import unittest/Decimal, the fixture module, and lookup/session objects.
- Lines 8–11: Reuse the existing savepoint-bound database setup/teardown.
- Lines 12–25: Create two distinct categories/platforms, two sold items, and one unsold $50 item. Sales produce $34 and $15 profit on different platforms/dates; retain IDs/request data for filter and mutation checks.
- Lines 26–38: Require revenue $200, fees $16, sold costs $120, shipping $15, profit $49, overall margin 24.50%, and mean sale margin 29.38%. Reconcile displayed row profits and grouped sums with totals; require 3 items, 2 sold, 1 unsold worth $50, and two recent sales.
- Lines 39–51: Check platform/category/date filters independently, inclusive same-day boundaries, start-only/end-only filters, all four filters together, nonexistent IDs, and incompatible-filter empty results with zero profit.
- Lines 52–63: Edit sale price and require total profit $85; edit purchase cost and require $75; delete the sale and require $15 plus $160 unsold value; reinsert and require $39. Each assertion calls a fresh report endpoint.
- Lines 64–70: Reject malformed/negative/zero IDs, invalid dates, reversed ranges, unknown fields, and repeated parameters with JSON 400 errors.
- Lines 71–82: Require zero-valued empty summary, then verify a $0.05 sale at 10% has fee $0.01 and identical SQL/Python profit/margin. Update revenue to zero and require both margin conventions to be 0.00%.

#### frontend/src/App.jsx

Root component imported by unchanged main.jsx. Uses lightweight hash navigation to mount Dashboard, Inventory, or Analytics without a routing dependency.

```text
  1 | import { useEffect, useState } from 'react'
  2 | import Inventory from './pages/Inventory'
  3 | import Dashboard from './pages/Dashboard'
  4 | import Analytics from './pages/Analytics'
  5 | 
  6 | const pages = { dashboard: Dashboard, inventory: Inventory, analytics: Analytics }
  7 | function currentPage() {
  8 |   const key = window.location.hash.slice(1)
  9 |   return Object.hasOwn(pages, key) ? key : 'dashboard'
 10 | }
 11 | 
 12 | export default function App() {
 13 |   const [page, setPage] = useState(currentPage)
 14 |   useEffect(() => {
 15 |     const navigate = () => setPage(currentPage())
 16 |     window.addEventListener('hashchange', navigate)
 17 |     return () => window.removeEventListener('hashchange', navigate)
 18 |   }, [])
 19 |   const Page = pages[page]
 20 |   return (
 21 |     <div className="app-shell">
 22 |       <header className="topbar">
 23 |         <a className="brand" href="#dashboard" aria-label="Vendalyt home"><span className="brand-mark" aria-hidden="true">V</span>vendalyt<span className="brand-dot">.</span></a>
 24 |         <span className="tagline">Track inventory. Understand profit. Sell smarter.</span>
 25 |       </header>
 26 |       <div className="workspace">
 27 |         <aside><p className="nav-label">WORKSPACE</p><nav aria-label="Main navigation">
 28 |           {Object.keys(pages).map((key) => <a key={key} href={`#${key}`} aria-current={page === key ? 'page' : undefined}>{key === 'inventory' ? 'Inventory & Sales' : key[0].toUpperCase() + key.slice(1)}</a>)}
 29 |         </nav><p className="sidebar-note">A little more organized.<br />A lot more in control.</p></aside>
 30 |         <main id="content" key={page}><Page /></main>
 31 |       </div>
 32 |       <footer>Vendalyt · Your inventory, in perspective.</footer>
 33 |     </div>
 34 |   )
 35 | }
```

- Lines 1–5: Import hooks and all three page components.
- Lines 6–11: Map allowed page keys to real components. currentPage reads the hash and allows only own keys; unknown/empty hashes safely select Dashboard.
- Lines 12–16: Initialize page from location, listen for hash changes, update state, and remove the listener on cleanup. Select the actual component from the known mapping.
- Lines 17–25: Render the brand header linking to Dashboard and the supplied product tagline.
- Lines 26–31: Map known pages into navigation links, mark the active page with aria-current, and render the selected page under a keyed main region. Changing page unmounts old requests/forms and fetches fresh data.
- Lines 32–35: Render the footer and close shell/component.

#### frontend/src/pages/Dashboard.jsx

Dashboard page mounted by App hash navigation. Fetches summary JSON through api.js and displays MetricCards, recent sales, and lookup-grouped profits.

```text
  1 | import { useEffect, useState } from 'react'
  2 | import { api, currency } from '../api'
  3 | import MetricCards from '../components/MetricCards'
  4 | 
  5 | export default function Dashboard() {
  6 |   const [data, setData] = useState(null)
  7 |   const [error, setError] = useState('')
  8 |   const [version, setVersion] = useState(0)
  9 |   useEffect(() => {
 10 |     const controller = new AbortController()
 11 |     api('/reports/summary', { signal: controller.signal }).then(setData).catch((failure) => {
 12 |       if (failure.name !== 'AbortError') setError(failure.message)
 13 |     })
 14 |     return () => controller.abort()
 15 |   }, [version])
 16 |   function refresh() {
 17 |     setData(null)
 18 |     setError('')
 19 |     setVersion(version + 1)
 20 |   }
 21 |   return (
 22 |     <>
 23 |       <header className="page-header"><div><p className="eyebrow">THE BIG PICTURE</p><h1>Dashboard</h1><p className="muted">Know what you own. See what you earn.</p></div><button onClick={refresh}>Refresh dashboard</button></header>
 24 |       {error && <p className="notice error" role="alert">{error}</p>}
 25 |       {!data && !error && <p className="empty" role="status">Loading your dashboard…</p>}
 26 |       {data && <>
 27 |         <MetricCards metrics={[
 28 |           ['Total revenue', currency(data.revenue)], ['Net realized profit', currency(data.net_profit)],
 29 |           ['Unsold inventory value', currency(data.unsold_inventory_value)], ['Items sold', data.sold_items],
 30 |         ]} />
 31 |         <p className="summary-line">{data.total_items} total items · {data.unsold_items} unsold · {currency(data.platform_fees)} marketplace fees · {data.average_profit_margin}% average sale margin</p>
 32 |         <section className="panel"><div className="panel-heading"><h2>Recent sales</h2><a href="#inventory">Manage inventory &amp; sales →</a></div>
 33 |           {!data.recent_sales.length ? <p className="empty">No completed sales yet. Your unsold inventory is tracked separately.</p> : <div className="table-scroll"><table><caption className="sr-only">Five most recent sales</caption><thead><tr><th scope="col">Item</th><th scope="col">Platform</th><th scope="col">Sale date</th><th scope="col">Revenue</th><th scope="col">Net profit</th></tr></thead><tbody>{data.recent_sales.map((sale) => <tr key={sale.id}><td>{sale.item_name}</td><td>{sale.platform_name}</td><td>{sale.sale_date}</td><td>{currency(sale.sale_price)}</td><td>{currency(sale.net_profit)}</td></tr>)}</tbody></table></div>}
 34 |         </section>
 35 |         <div className="breakdowns">{[['Profit by platform', data.by_platform], ['Profit by category', data.by_category]].map(([title, rows]) => <section className="panel" key={title}><div className="panel-heading"><h2>{title}</h2></div>{rows.length ? <ul className="performance">{rows.map((row) => <li key={row.id}><span>{row.name}<small>{row.sold_items} sold</small></span><strong>{currency(row.net_profit)}</strong></li>)}</ul> : <p className="empty">No sales to summarize yet.</p>}</section>)}</div>
 36 |       </>}
 37 |     </>
 38 |   )
 39 | }
```

- Lines 1–4: Import React hooks, Fetch/currency helpers, and the reusable metric cards.
- Lines 5–8: Initialize summary data, error message, and a refresh-version counter.
- Lines 9–15: On mount or version change, request PostgreSQL summary data with an abort signal. Store the response, expose non-abort failures, and abort on unmount.
- Lines 16–20: Clear stale data/error and increment the version to trigger a new request.
- Lines 21–25: Render Dashboard heading and Refresh action, error alert, and loading status while awaiting data.
- Lines 26–31: Once loaded, display backend revenue, realized profit, unsold purchase value, and sold count with USD formatting. Show total/unsold counts, marketplace fees, and the arithmetic average sale margin.
- Lines 32–34: Render five recent sales or a useful empty state. The inventory link switches pages; the table maps stored item/platform/date/revenue/profit fields, not hardcoded examples.
- Lines 35–39: Render separate platform/category panels by mapping backend groups. Show names, sold counts, and profit, or empty explanations; close the conditional page/component.

#### frontend/src/pages/Analytics.jsx

Analytics page mounts fresh when selected. Holds draft/applied filters separately, fetches reports/lookups through api.js, and renders database rows/totals.

```text
  1 | import { useEffect, useState } from 'react'
  2 | import { api, currency } from '../api'
  3 | import MetricCards from '../components/MetricCards'
  4 | import ReportFilters from '../components/ReportFilters'
  5 | 
  6 | const emptyFilters = { platform_id: '', category_id: '', start_date: '', end_date: '' }
  7 | 
  8 | export default function Analytics() {
  9 |   const [filters, setFilters] = useState(emptyFilters)
 10 |   const [applied, setApplied] = useState(emptyFilters)
 11 |   const [categories, setCategories] = useState([])
 12 |   const [platforms, setPlatforms] = useState([])
 13 |   const [report, setReport] = useState(null)
 14 |   const [busy, setBusy] = useState(true)
 15 |   const [error, setError] = useState('')
 16 |   const [version, setVersion] = useState(0)
 17 |   useEffect(() => {
 18 |     const controller = new AbortController()
 19 |     const query = new URLSearchParams(Object.entries(applied).filter(([, value]) => value !== ''))
 20 |     Promise.all([api(`/reports/profit?${query}`, { signal: controller.signal }), api('/categories', { signal: controller.signal }), api('/platforms', { signal: controller.signal })])
 21 |       .then(([nextReport, nextCategories, nextPlatforms]) => { setReport(nextReport); setCategories(nextCategories); setPlatforms(nextPlatforms) })
 22 |       .catch((failure) => { if (failure.name !== 'AbortError') setError(failure.message) })
 23 |       .finally(() => { if (!controller.signal.aborted) setBusy(false) })
 24 |     return () => controller.abort()
 25 |   }, [applied, version])
 26 |   function apply(next = filters) {
 27 |     setBusy(true)
 28 |     setError('')
 29 |     setReport(null)
 30 |     setApplied({ ...next })
 31 |     setVersion(version + 1)
 32 |   }
 33 |   function reset() {
 34 |     setFilters(emptyFilters)
 35 |     apply(emptyFilters)
 36 |   }
 37 |   return (
 38 |     <>
 39 |       <header className="page-header"><div><p className="eyebrow">FROM SALES TO INSIGHT</p><h1>Analytics</h1><p className="muted">Find the story behind your profit.</p></div></header>
 40 |       {error && <p className="notice error" role="alert">{error}</p>}
 41 |       <ReportFilters values={filters} categories={categories} platforms={platforms} busy={busy} onChange={setFilters} onApply={() => apply()} onReset={reset} />
 42 |       {busy && <p className="empty" role="status">Generating your report…</p>}
 43 |       {report && <>
 44 |         <MetricCards metrics={[
 45 |           ['Revenue', currency(report.totals.revenue)], ['Marketplace fees', currency(report.totals.platform_fees)],
 46 |           ['Purchase costs', currency(report.totals.purchase_costs)], ['Shipping costs', currency(report.totals.shipping_costs)],
 47 |           ['Net profit', currency(report.totals.net_profit)], ['Profit margin', `${report.totals.profit_margin}%`],
 48 |         ]} />
 49 |         <section className="panel"><div className="panel-heading"><div><h2>Profitability report</h2><p className="muted">{report.totals.sold_items} sales · Sale dates are inclusive. Fees use each sale’s saved percentage.</p></div></div>
 50 |           {!report.sales.length ? <p className="empty">No sales match these filters. Try another date range or reset the filters.</p> : <div className="table-scroll"><table><caption className="sr-only">Filtered sale profitability</caption>
 51 |             <thead><tr>{['Item', 'Category', 'Platform', 'Sale date', 'Revenue', 'Fees', 'Purchase cost', 'Shipping', 'Net profit', 'Margin'].map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
 52 |             <tbody>{report.sales.map((sale) => <tr key={sale.id}><td>{sale.item_name}</td><td>{sale.category_name}</td><td>{sale.platform_name}</td><td>{sale.sale_date}</td><td>{currency(sale.sale_price)}</td><td>{currency(sale.platform_fee)}</td><td>{currency(sale.purchase_price)}</td><td>{currency(sale.shipping_cost)}</td><td>{currency(sale.net_profit)}</td><td>{sale.profit_margin}%</td></tr>)}</tbody>
 53 |           </table></div>}
 54 |         </section>
 55 |         <p className="muted">Profit margin is total net profit divided by revenue. Unsold purchases are excluded. A zero-revenue margin is shown as 0.00%.</p>
 56 |       </>}
 57 |     </>
 58 |   )
 59 | }
```

- Lines 1–5: Import hooks, API/currency helpers, metric cards, and the reusable filter form.
- Lines 6–7: Define empty values for the four optional filters. Empty values are omitted from outgoing query parameters.
- Lines 8–16: Initialize draft/applied filter objects, lookup arrays, report data, loading/error state, and refresh counter.
- Lines 17–20: Build URLSearchParams from nonempty applied values and start report/category/platform requests with one AbortController.
- Lines 21–25: After all responses arrive, update report/lookups. Report non-abort failures, end busy only when still mounted, and abort on cleanup. Applied filters/version are effect dependencies.
- Lines 26–32: Begin a new request by clearing error/stale report, storing a copy of the chosen filters, and incrementing the version even for unchanged filters.
- Lines 33–36: Clear draft controls and apply the empty filter set so Reset also reloads all sales.
- Lines 37–42: Render Analytics heading, error alert, controlled ReportFilters props/callbacks, and loading feedback.
- Lines 43–48: Render six totals from PostgreSQL: revenue, fees, purchase costs, shipping, net profit, and overall margin. Formatting does not recompute money.
- Lines 49–50: Render the report heading/count and inclusive-date explanation. Show a meaningful no-match message or a horizontally scrollable table.
- Lines 51–54: Map column labels and sale-ID-keyed rows into the report. Display item/category/platform/date, financial fields, and per-sale margin; close the table/panel.
- Lines 55–59: Explain overall margin, unsold exclusion, and the zero-revenue convention, then close the report conditional and component.

#### frontend/src/components/ReportFilters.jsx

Controlled filter form owned by Analytics. Props provide draft values, fetched lookups, request state, and change/apply/reset callbacks.

```text
  1 | export default function ReportFilters({ values, categories, platforms, busy, onChange, onApply, onReset }) {
  2 |   function change(event) {
  3 |     onChange({ ...values, [event.target.name]: event.target.value })
  4 |   }
  5 |   return (
  6 |     <form className="panel filters" onSubmit={(event) => { event.preventDefault(); onApply(); }}>
  7 |       <fieldset disabled={busy}>
  8 |         <div className="filter-grid">
  9 |           <div className="field"><label htmlFor="filter-platform">Platform</label><select id="filter-platform" name="platform_id" value={values.platform_id} onChange={change}>
 10 |             <option value="">All platforms</option>{platforms.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
 11 |           </select></div>
 12 |           <div className="field"><label htmlFor="filter-category">Category</label><select id="filter-category" name="category_id" value={values.category_id} onChange={change}>
 13 |             <option value="">All categories</option>{categories.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
 14 |           </select></div>
 15 |           <div className="field"><label htmlFor="filter-start">Start date</label><input id="filter-start" type="date" name="start_date" value={values.start_date} onChange={change} /></div>
 16 |           <div className="field"><label htmlFor="filter-end">End date</label><input id="filter-end" type="date" name="end_date" min={values.start_date || undefined} value={values.end_date} onChange={change} /></div>
 17 |         </div>
 18 |         <div className="form-actions"><button className="primary" type="submit">{busy ? 'Loading…' : 'Apply filters'}</button><button type="button" onClick={onReset}>Reset filters</button></div>
 19 |       </fieldset>
 20 |     </form>
 21 |   )
 22 | }
```

- Lines 1–4: Declare props. The shared change handler copies draft filters and updates the field named by the input event.
- Lines 5–8: Render a form that prevents page navigation and calls onApply. Disable its fieldset during requests and begin a responsive filter grid.
- Lines 9–11: Bind platform choice to draft state; All platforms is the empty placeholder, while actual choices are mapped from database lookup records.
- Lines 12–14: Bind category choice similarly, using database IDs/names and an empty All categories placeholder.
- Lines 15–17: Bind optional start/end date controls. The end date minimum follows the current start date as a client convenience; Flask still validates ranges.
- Lines 18–22: Apply submits the draft with loading text; Reset is a non-submit callback. Close the fieldset/form/component.

#### frontend/src/components/MetricCards.jsx

Small reusable display component used by Dashboard and Analytics. Receives an array of [label,value] pairs; has no effects/state/API logic.

```text
  1 | export default function MetricCards({ metrics }) {
  2 |   return <div className="metrics">{metrics.map(([label, value]) => <div className="panel metric" key={label}><p>{label}</p><strong>{value}</strong></div>)}</div>
  3 | }
```

- Lines 1–3: Map each labeled metric into a keyed styled panel. Render its supplied label and formatted value in semantic text, without recalculating backend financial data.

#### frontend/src/index.css

Documentation and runnable instructions; read by the user and not imported by the app.

```text
  1 | :root { font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #20352f; background: #f5f7f5; font-synthesis: none; text-rendering: optimizeLegibility; }
  2 | * { box-sizing: border-box; }
  3 | body { margin: 0; }
  4 | button, input, select { font: inherit; }
  5 | button, input, select { border: 1px solid #bdcbc3; border-radius: 7px; padding: 10px 14px; }
  6 | button { cursor: pointer; background: white; color: #294a3d; font-weight: 600; }
  7 | button:hover:not(:disabled) { background: #edf3ee; }
  8 | button:disabled { opacity: .55; cursor: not-allowed; }
  9 | :focus-visible { outline: 3px solid #43957d; outline-offset: 3px; }
 10 | a { color: inherit; }
 11 | h1, h2, p { margin: 0; }
 12 | h1 { font-size: clamp(28px, 4vw, 38px); letter-spacing: -1.3px; margin: 9px 0; }
 13 | h2 { font-size: 18px; letter-spacing: -.3px; }
 14 | .topbar { min-height: 86px; padding: 20px 38px; display: flex; align-items: center; justify-content: space-between; gap: 20px; background: white; border-bottom: 1px solid #dde5df; }
 15 | .brand { display: inline-flex; align-items: center; gap: 9px; text-decoration: none; font-size: 27px; font-weight: 750; letter-spacing: -1px; }
 16 | .brand-mark { display: grid; place-items: center; width: 35px; height: 35px; background: #245443; color: #fff; border-radius: 9px; font-size: 24px; }
 17 | .brand-dot { color: #538f62; margin-left: -8px; }
 18 | .tagline, .muted { color: #64746c; font-size: 14px; line-height: 1.6; }
 19 | .workspace { display: grid; grid-template-columns: 216px minmax(0, 1fr); min-height: calc(100vh - 137px); }
 20 | aside { padding: 36px 22px; border-right: 1px solid #dde5df; background: #fafcf9; }
 21 | .nav-label, .eyebrow { font-size: 11px; letter-spacing: 1.6px; font-weight: 700; color: #64746c; }
 22 | nav { margin-top: 18px; }
 23 | nav a { display: flex; gap: 12px; padding: 12px; border-radius: 7px; text-decoration: none; color: #245443; background: #e6eee5; font-size: 14px; font-weight: 650; }
 24 | .sidebar-note { margin: 60px 10px 0; color: #64746c; font-size: 12px; line-height: 1.8; }
 25 | main { padding: 42px clamp(18px, 4vw, 58px); width: 100%; max-width: 1550px; margin: 0 auto; min-width: 0; }
 26 | .page-header { display: flex; justify-content: space-between; align-items: center; gap: 24px; margin-bottom: 32px; }
 27 | .primary { background: #245443; color: white; border-color: #245443; white-space: nowrap; }
 28 | .primary:hover:not(:disabled) { background: #183e30; }
 29 | .panel { background: white; border: 1px solid #dbe4dd; border-radius: 12px; overflow: hidden; margin-bottom: 24px; box-shadow: 0 3px 10px #20352f04; }
 30 | .panel-heading { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 24px; border-bottom: 1px solid #e7ece8; }
 31 | .count { display: inline-block; color: #64746c; background: #f0f4ef; padding: 3px 8px; margin-left: 6px; border-radius: 6px; font-size: 12px; vertical-align: middle; }
 32 | .table-scroll { overflow-x: auto; }
 33 | table { width: 100%; border-collapse: collapse; font-size: 13px; text-align: left; }
 34 | th { padding: 15px 20px; background: #fafbf9; color: #64746c; font-size: 11px; letter-spacing: .3px; white-space: nowrap; }
 35 | td { padding: 20px; border-top: 1px solid #edf0ec; }
 36 | tbody tr:hover { background: #fcfdfb; }
 37 | .item-condition { display: block; margin-top: 5px; color: #64746c; font-size: 12px; }
 38 | .money { font-variant-numeric: tabular-nums; white-space: nowrap; }
 39 | .badge { display: inline-block; font-size: 11px; padding: 5px 9px; border-radius: 20px; font-weight: 650; }
 40 | .unsold { background: #f7f1df; color: #735b20; }
 41 | .sold { background: #e7f2e9; color: #285c39; }
 42 | .row-actions { display: flex; gap: 6px; }
 43 | .row-actions button { padding: 6px 9px; font-size: 12px; }
 44 | .danger { color: #a63737; }
 45 | .empty { text-align: center; padding: 64px 24px; color: #64746c; line-height: 1.8; }
 46 | .empty h2 { color: #20352f; margin-bottom: 8px; }
 47 | .form-panel { padding: 24px; }
 48 | form { margin-top: 20px; }
 49 | fieldset { border: 0; padding: 0; margin: 0; min-width: 0; }
 50 | .form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
 51 | .field { display: flex; flex-direction: column; gap: 8px; }
 52 | label { font-size: 13px; font-weight: 600; }
 53 | input, select { width: 100%; min-width: 0; background: white; color: #20352f; }
 54 | .form-actions { display: flex; gap: 10px; margin-top: 24px; }
 55 | .notice { padding: 14px 18px; border-radius: 8px; margin-bottom: 20px; line-height: 1.6; font-size: 14px; }
 56 | .error { background: #fff0ee; color: #8a3030; border: 1px solid #edccc7; }
 57 | .success { background: #eaf4eb; color: #285c39; border: 1px solid #cbdfcd; }
 58 | footer { border-top: 1px solid #dde5df; padding: 18px 38px; color: #64746c; font-size: 11px; background: white; }
 59 | .sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
 60 | @media (max-width: 900px) { .workspace { grid-template-columns: 1fr; } aside { padding: 16px 22px; border-right: 0; border-bottom: 1px solid #dde5df; } .nav-label, .sidebar-note { display: none; } nav { margin: 0; } nav a { width: fit-content; } .tagline { display: none; } main { padding-top: 28px; } }
 61 | @media (max-width: 560px) { .topbar { padding: 18px 22px; } .page-header { align-items: flex-start; flex-direction: column; } .form-grid { grid-template-columns: 1fr; } .panel-heading { padding: 18px; } footer { padding: 18px 22px; } }
 62 | 
 63 | .section-actions { display: flex; justify-content: flex-end; margin: -12px 0 24px; }
 64 | nav a { background: transparent; margin-bottom: 6px; }
 65 | nav a[aria-current="page"] { background: #e6eee5; }
 66 | .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 16px; margin-bottom: 24px; }
 67 | .metric { padding: 24px; margin: 0; }
 68 | .metric p { color: #64746c; font-size: 12px; margin-bottom: 12px; }
 69 | .metric strong { font-size: clamp(22px, 2.4vw, 30px); letter-spacing: -1px; overflow-wrap: anywhere; }
 70 | .summary-line { margin: 0 0 24px; color: #64746c; font-size: 13px; line-height: 1.8; }
 71 | .breakdowns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
 72 | .performance { list-style: none; padding: 0 24px; margin: 0; }
 73 | .performance li { display: flex; justify-content: space-between; gap: 16px; padding: 20px 0; border-bottom: 1px solid #edf0ec; }
 74 | .performance li:last-child { border: 0; }
 75 | .performance small { display: block; color: #64746c; margin-top: 5px; }
 76 | .filters { padding: 24px; margin-top: 0; }
 77 | .filter-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
 78 | @media (max-width: 900px) { nav { display: flex; flex-wrap: wrap; gap: 8px; } nav a { margin: 0; } .filter-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
 79 | @media (max-width: 560px) { .filter-grid, .breakdowns { grid-template-columns: 1fr; } .panel-heading a { font-size: 12px; } .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; } .metric { padding: 16px; } }
```

- Line 1: Use a system-font fallback stack, green-gray text/background, and readable rendering; Inter is used only if already available.
- Line 2: Include padding and borders in all element widths to simplify responsive sizing.
- Line 3: Remove the browser’s default body margin.
- Line 4: Make form controls inherit the application font.
- Line 5: Give controls consistent borders, rounded corners, and padding.
- Line 6: Make enabled buttons look clickable with a white surface, green text, and emphasized labels.
- Line 7: Change only enabled button backgrounds on hover.
- Line 8: Dim disabled buttons and show their unavailable pointer state.
- Line 9: Provide a visible three-pixel keyboard-focus ring with offset.
- Line 10: Let links inherit surrounding text color.
- Line 11: Remove default heading/paragraph margins so layout rules control spacing.
- Line 12: Scale the main heading within 28–38 pixels, tighten tracking, and add vertical spacing.
- Line 13: Size secondary headings at 18 pixels with slightly tighter tracking.
- Line 14: Create a spaced flex topbar with a white surface, minimum height, padding, and bottom divider.
- Line 15: Lay out the brand as an inline flex link with a bold, tightly spaced wordmark.
- Line 16: Center the decorative V inside a green rounded square with white text.
- Line 17: Color and position the wordmark dot.
- Line 18: Use smaller muted supporting text with comfortable line height.
- Line 19: Use a two-column desktop workspace; minmax(0,1fr) lets content shrink without widening the document.
- Line 20: Give the sidebar spacing, a subtle surface, and a right divider.
- Line 21: Style navigation labels/eyebrow text with small uppercase-style tracking and weight.
- Line 22: Separate navigation from its section label.
- Line 23: Style the active navigation link as a padded green-tinted flex row without underlining.
- Line 24: Position the sidebar note with subdued small text and readable line height.
- Line 25: Constrain and center main content; responsive padding and min-width:0 allow tables to scroll inside their container.
- Line 26: Align the page heading and Add button with a flex row, gap, and bottom spacing.
- Line 27: Use green primary buttons with white text and prevent their labels wrapping.
- Line 28: Darken enabled primary buttons on hover.
- Line 29: Give panels white surfaces, borders, rounded corners, clipping, spacing, and a subtle shadow.
- Line 30: Lay out panel title/actions with a divider, padding, and flexible spacing.
- Line 31: Style the item count as a small muted pill aligned with its heading.
- Line 32: Allow the table container to scroll horizontally when columns exceed the available width.
- Line 33: Make the table full width with collapsed borders, small text, and left alignment.
- Line 34: Distinguish headers with subtle background, compact uppercase-sized text, spacing, and no wrapping.
- Line 35: Pad cells and separate rows with thin borders.
- Line 36: Highlight hovered table rows subtly.
- Line 37: Put condition text below the item name in smaller muted type.
- Line 38: Use tabular numerals for aligned prices and keep currency on one line.
- Line 39: Give status badges small padded rounded shapes and emphasized text.
- Line 40: Use amber tones for unsold status.
- Line 41: Use green tones for sold status; visible text also conveys the state.
- Line 42: Lay out row actions side by side with a small gap.
- Line 43: Keep row buttons smaller than page-level controls.
- Line 44: Color destructive-action labels red.
- Line 45: Center empty/loading messages with generous padding and readable muted text.
- Line 46: Give empty-state headings stronger text color and spacing.
- Line 47: Pad the add/edit form panel.
- Line 48: Separate the form controls from their explanatory heading.
- Line 49: Remove default fieldset border/spacing and allow it to shrink inside the grid.
- Line 50: Use two equal shrinkable columns with 20-pixel gaps for desktop form fields.
- Line 51: Stack each explicit label above its control with an eight-pixel gap.
- Line 52: Use compact emphasized text for labels.
- Line 53: Make inputs/selects fill their grid cells without forcing overflow and use readable surface/text colors.
- Line 54: Lay out form actions in a row with spacing above and between buttons.
- Line 55: Give notices consistent padding, radius, spacing, font size, and line height.
- Line 56: Use pale red surfaces/borders and dark red text for errors.
- Line 57: Use pale green surfaces/borders and dark green text for success.
- Line 58: Style the footer with a divider, white surface, padding, and small muted text.
- Line 59: Visually hide the table caption while keeping it available to screen readers; clip its one-pixel box without display:none.
- Line 60: At 900px or narrower, switch to one content column, turn the sidebar into a compact top navigation strip, hide secondary sidebar text/tagline, and reduce top content spacing.
- Line 61: At 560px or narrower, reduce header/footer padding, stack page heading/actions and form fields, and tighten panel-heading spacing.
- Line 62: Blank separator; no CSS behavior.
- Line 63: Right-align the top sale action and give it spacing before the panels.
- Line 64: Remove the universal active background and space desktop nav links; the active selector below supplies the highlight.
- Line 65: Highlight only the current page using its accessible aria-current state.
- Line 66: Create a responsive metric grid with shrinkable minimum-width cards and consistent gaps/margins.
- Line 67: Pad metric cards and remove their ordinary panel bottom margin inside the grid.
- Line 68: Style metric labels as small muted text with space above the value.
- Line 69: Scale metric values responsively, tighten tracking, and allow large totals to wrap rather than overflow.
- Line 70: Style inventory/fee/average-margin context below the primary metrics.
- Line 71: Use two equal shrinkable columns for platform/category breakdowns.
- Line 72: Remove list markers/margins and pad grouped-performance lists.
- Line 73: Align lookup names/counts and profit values with gaps, padding, and row separators.
- Line 74: Remove the last list-row separator.
- Line 75: Place sold counts beneath lookup names in smaller muted text.
- Line 76: Pad filter panels and reset default form top margin.
- Line 77: Use four equal shrinkable desktop columns for the four filters.
- Line 78: At tablet width wrap navigation horizontally and reduce filters to two columns.
- Line 79: At phone width stack filters/breakdowns, shrink secondary links, and use two compact metric columns.

### 4. Architecture and integration walkthrough

Analytics draft filters → Apply stores applied filters → URLSearchParams → /api/reports/profit → validated WHERE clauses → joined sale/item SELECT plus PostgreSQL SUM/AVG → shared row serializer/totals → React metrics/table. Dashboard → /api/reports/summary → PostgreSQL inventory/sales/group aggregates → MetricCards/recent/group panels. Navigation unmounts old pages and refetches current data.

### 5. Database explanation

All reporting reads PostgreSQL. Rounded per-sale SQL fees match Decimal ROUND_HALF_UP; profit subtracts sold purchase cost/fee/shipping. SUMs join each Sale to exactly one Item, preventing double counting. Overall margin is total profit/revenue; average margin is the mean of displayed per-sale margins. Both use 0 when revenue/price is zero. Unsold value uses NOT EXISTS on sales, excluding it from realized losses. Platform/category group queries GROUP BY lookup IDs/names. ORM filter values are bound parameters; dates compare sale_date inclusively.

### 6. Tests executed

At the Phase 4 boundary: 24 backend tests passed, including report totals, independent/combined/inclusive/empty filters, rounding, and changes after sale/item insert/update/delete. Build and lint passed. SQL grouped profit sums and row totals reconcile. Final cross-layer browser verification appears in Phase 5.

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -v
cd frontend
npm run build
npm run lint
```

### 7. Integration verification

Backend/API/SQLAlchemy/PostgreSQL integration verified by the full database suite. React request/form/table source and build/lint verified; live browser coverage of this phase is recorded in Phase 5.

### 8. Issues and limitations

No external deployment, authentication, index benchmarking, or concurrent-user/isolation demonstrations are added. The PostgreSQL schema is local course development; sample marketplace fees are illustrative. Historical snapshots preserve this phase even where active files evolved later.

### 9. How to run and test this phase myself

The final application runs with `python3 run.py` from the root; open
http://127.0.0.1:5173 and stop with Ctrl+C. For manual separate servers, run
Flask on 5001 and Vite on 5173 as documented in README.md. Do not run the
historical source copies as independent installations.

### 10. CS 348 rubric coverage

Adds the 25-point filtering/reporting workflow, including platform/category/date filters and fresh PostgreSQL results after writes. Both lookup dropdowns remain dynamic. Supports the required before/after professor demonstration.

### 11. Readiness for the next phase

Phase 4 is complete. The user explicitly approved continuation through all remaining phases, so no intermediate approval gate was required.
