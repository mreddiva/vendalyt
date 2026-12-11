## PHASE 5 COMPLETE — UI Polish, Integration Testing, and Demo Preparation

### 1. What was implemented

Completed browser acceptance testing and regression, polished title/error handling, added explicit repeatable demo data and a one-command launcher, prepared the README and professor/interview guide, and assessed rubric readiness.

### 2. Files created or modified

- `run.py` — One-command local launcher using Python stdlib plus existing backend packages after re-exec. It is invoked by the user, not imported by Flask. It never initializes/resets/seeds data.
- `backend/app.py` — Application factory used by Flask CLI, tests, and run.py. Registers inventory/lookup/sales (and later report) blueprints; shared error handling and explicit setup commands prevent startup data resets.
- `backend/demo.py` — Explicit sample-data loader called only by the demo-data CLI. Uses existing lookup defaults and preserves user-edited demo records.
- `backend/tests/test_demo.py` — Final demo-loader regression test; uses the same isolated PostgreSQL fixture and real Flask CLI commands.
- `frontend/src/pages/Inventory.jsx` — Controller for inventory and sales. App mounts this page; it fetches through api.js and passes data/callbacks to ItemForm, ItemTable, SaleForm, and SalesTable.
- `frontend/index.html` — Vite HTML entry. Phase 5 changes the browser title from the inventory-only name to the full resale workspace.
- `frontend/tests/inventory.browser.cjs` — Documentation and user instructions.
- `frontend/tests/workflow.browser.cjs` — Full Chrome acceptance test using real APIs and uniquely named records. Real sale/report mutations are cleaned up in finally; it does not reset other records.
- `README.md` — Documentation and user instructions.
- `docs/demo-guide.md` — Documentation and user instructions.
- `docs/phase-5-walkthrough.md` — this numbered source/report document.

### 3. Complete line-by-line code walkthrough

The full contents are shown below. Line references apply to each listing, not to
this Markdown document. Blank lines separate sections; closing braces/tags finish
the enclosing structure. Each explanation covers the exact identified lines.

#### run.py

One-command local launcher using Python stdlib plus existing backend packages after re-exec. It is invoked by the user, not imported by Flask. It never initializes/resets/seeds data.

```text
  1 | #!/usr/bin/env python3
  2 | """Run the local Vendalyt database, Flask API, and Vite UI from one terminal."""
  3 | import os
  4 | from pathlib import Path
  5 | import shutil
  6 | import signal
  7 | import socket
  8 | import subprocess
  9 | import sys
 10 | import time
 11 | import urllib.error
 12 | import urllib.request
 13 | 
 14 | 
 15 | ROOT = Path(__file__).resolve().parent
 16 | PYTHON = ROOT / "backend/.venv/bin/python"
 17 | 
 18 | 
 19 | def main():
 20 |     os.chdir(ROOT)
 21 |     if not PYTHON.exists():
 22 |         raise RuntimeError("Create backend/.venv and install backend/requirements.txt first. See README.md.")
 23 |     if Path(sys.prefix) != ROOT / "backend/.venv":
 24 |         os.execv(str(PYTHON), [str(PYTHON), str(ROOT / "run.py")])
 25 |     if not (ROOT / "frontend/node_modules/.bin/vite").exists() or not shutil.which("npm"):
 26 |         raise RuntimeError("Run npm ci inside frontend first, and make sure Node.js/npm are installed.")
 27 |     from backend.app import create_app
 28 |     from backend.models import db
 29 |     from sqlalchemy import text
 30 |     app = create_app()
 31 |     with app.app_context():
 32 |         url = db.engine.url
 33 |         host = url.query.get("host", url.host)
 34 |         port = str(url.query.get("port", url.port or 5432))
 35 |         if host == "/private/tmp" and port == "5433" and (ROOT / ".pgdata/PG_VERSION").exists():
 36 |             pg_ctl = shutil.which("pg_ctl")
 37 |             for location in ("/opt/homebrew/opt/postgresql@17/bin/pg_ctl", "/usr/local/opt/postgresql@17/bin/pg_ctl"):
 38 |                 if not pg_ctl and Path(location).exists():
 39 |                     pg_ctl = location
 40 |             if not pg_ctl:
 41 |                 raise RuntimeError("PostgreSQL pg_ctl is missing. See PostgreSQL setup in README.md.")
 42 |             status = subprocess.run([pg_ctl, "-D", str(ROOT / ".pgdata"), "status"], capture_output=True)
 43 |             if status.returncode:
 44 |                 subprocess.run([pg_ctl, "-D", str(ROOT / ".pgdata"), "-l", str(ROOT / ".pgdata/server.log"),
 45 |                                 "-o", "-p 5433 -k /private/tmp -h ''", "start"], check=True)
 46 |         db.session.execute(text("SELECT 1 FROM categories LIMIT 1"))
 47 |     for port in (5001, 5173):
 48 |         with socket.socket() as probe:
 49 |             probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
 50 |             try:
 51 |                 probe.bind(("127.0.0.1", port))
 52 |             except OSError:
 53 |                 raise RuntimeError(f"Port {port} is already in use. Stop the previous server with Ctrl+C first.") from None
 54 |     processes = []
 55 |     def stop(signum, frame):
 56 |         raise KeyboardInterrupt
 57 |     signal.signal(signal.SIGTERM, stop)
 58 |     try:
 59 |         processes.append(subprocess.Popen([str(PYTHON), "-m", "flask", "--app", "backend.app:create_app", "run", "--port", "5001"]))
 60 |         processes.append(subprocess.Popen([shutil.which("npm"), "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"], cwd=ROOT / "frontend", start_new_session=True))
 61 |         deadline = time.monotonic() + 20
 62 |         for endpoint in ("http://127.0.0.1:5001/api/health", "http://127.0.0.1:5173"):
 63 |             while True:
 64 |                 if any(process.poll() is not None for process in processes):
 65 |                     raise RuntimeError("A development server exited. Check its output above.")
 66 |                 try:
 67 |                     with urllib.request.urlopen(endpoint, timeout=1) as response:
 68 |                         if response.status == 200:
 69 |                             break
 70 |                 except (urllib.error.URLError, TimeoutError):
 71 |                     pass
 72 |                 if time.monotonic() > deadline:
 73 |                     raise RuntimeError("Startup timed out. Check the database and server output.")
 74 |                 time.sleep(0.2)
 75 |         print("\nVendalyt is ready: http://127.0.0.1:5173\nPress Ctrl+C once to stop Flask and Vite. Your data stays saved.\n", flush=True)
 76 |         while all(process.poll() is None for process in processes):
 77 |             time.sleep(0.5)
 78 |         raise RuntimeError("A development server stopped unexpectedly.")
 79 |     except KeyboardInterrupt:
 80 |         print("\nStopping Vendalyt. PostgreSQL remains available for the next run.", flush=True)
 81 |     finally:
 82 |         for process in processes:
 83 |             if process.poll() is None:
 84 |                 if process.args[0] == shutil.which("npm"):
 85 |                     os.killpg(process.pid, signal.SIGTERM)
 86 |                 else:
 87 |                     process.terminate()
 88 |         for process in processes:
 89 |             try:
 90 |                 process.wait(timeout=5)
 91 |             except subprocess.TimeoutExpired:
 92 |                 process.kill()
 93 |                 process.wait()
 94 | 
 95 | 
 96 | if __name__ == "__main__":
 97 |     try:
 98 |         main()
 99 |     except RuntimeError as error:
100 |         print(f"Vendalyt could not start: {error}", file=sys.stderr)
101 |         sys.exit(1)
102 |     except Exception:
103 |         print("Vendalyt could not start. Check the prerequisites, available ports, and database connection in README.md.", file=sys.stderr)
104 |         sys.exit(1)
```

- Lines 1–14: Declare a Python script and its purpose; import OS/path/process/signal/socket/time/HTTP helpers. No new dependency is added.
- Lines 15–18: Resolve the project folder from this file and locate the existing backend virtual-environment interpreter.
- Lines 19–24: Run from the project root. Require the virtual environment, then re-exec this script under it when launched with system python3; sys.prefix distinguishes the venv even when executables are symlinks.
- Lines 25–30: Require Vite dependencies and npm, then import create_app/db/SQL text under the correct interpreter and configure the actual application.
- Lines 31–35: Read the configured engine URL internally. Only manage the known /private/tmp:5433 project cluster when its PG_VERSION exists; custom configured databases are simply used, not initialized.
- Lines 36–41: Find pg_ctl on PATH or standard Intel/Apple Silicon Homebrew PostgreSQL 17 paths. Report an actionable error when absent.
- Lines 42–46: Check cluster status without printing it; if stopped, start that existing cluster with its Unix socket/port and disabled TCP. Then SELECT categories to verify configured database/schema access.
- Lines 47–53: Probe loopback ports 5001/5173, allowing address reuse after shutdown. Refuse occupied ports with an actionable message; never kill an unknown process.
- Lines 54–57: Track owned child processes and convert SIGTERM into the same cleanup path as Ctrl+C.
- Lines 58–61: Spawn Flask without debugger/reloader and Vite in its own process group so npm and its child can be stopped together. Set a bounded readiness deadline.
- Lines 62–74: Poll real health/frontend HTTP endpoints while checking neither server has exited. Retry connection/timeouts briefly; fail clearly on process exit or deadline.
- Lines 75–78: Print the ready URL only after both endpoints return HTTP 200; supervise until either server exits, treating an unexpected exit as failure.
- Lines 79–80: Handle Ctrl+C/SIGTERM with a short message; leave PostgreSQL/data available for later runs.
- Lines 81–95: Stop only owned running children: signal the npm process group and terminate Flask. Wait up to five seconds, then kill/wait for a stubborn tracked process so the launcher can exit.
- Lines 96–104: Run main only as the entry script. Print safe actionable RuntimeError messages; other failures get a generic prerequisites/database message, not raw credentials/SQL. Exit nonzero on startup failure.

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
 80 |     @app.cli.command("demo-data")
 81 |     def demo_data():
 82 |         """Add new representative demo items without rewriting existing records."""
 83 |         from backend.seed import seed_data
 84 |         from backend.demo import load_demo_data
 85 |         try:
 86 |             seed_data()
 87 |             load_demo_data()
 88 |         except SQLAlchemyError:
 89 |             db.session.rollback()
 90 |             raise click.ClickException("Demo data could not be added; check the database configuration.") from None
 91 |         click.echo("Demo data ready. Existing items, sales, and fee snapshots were preserved.")
 92 | 
 93 |     return app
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
- Lines 80–92: Register explicit demo-data CLI. First seed missing base lookups/items, then add representative records. The demo batch commits separately after base seed. Roll back database failures with a safe Click error and print success without altering existing records.
- Lines 93–93: Return the fully configured app; ordinary startup does not call any seed/demo CLI.

#### backend/demo.py

Explicit sample-data loader called only by the demo-data CLI. Uses existing lookup defaults and preserves user-edited demo records.

```text
  1 | from datetime import date
  2 | from decimal import Decimal
  3 | 
  4 | from backend.models import Category, Item, Platform, Sale, db
  5 | 
  6 | 
  7 | def load_demo_data():
  8 |     examples = (
  9 |         ("Vendalyt demo — sneakers", "Sneakers", "100", "eBay", "160", "10", "2026-11-02"),
 10 |         ("Vendalyt demo — hoodie", "Clothing", "30", "Depop", "65", "5", "2026-11-03"),
 11 |         ("Vendalyt demo — headphones", "Electronics", "80", "eBay", "60", "8", "2026-11-04"),
 12 |         ("Vendalyt demo — collectible", "Collectibles", "45", None, None, None, None),
 13 |     )
 14 |     for name, category_name, purchase, platform_name, price, shipping, sold_on in examples:
 15 |         existing = db.session.scalar(db.select(Item).filter_by(name=name))
 16 |         if existing is not None:
 17 |             continue
 18 |         category = db.session.scalar(db.select(Category).filter_by(name=category_name))
 19 |         item = Item(name=name, category_id=category.id, purchase_price=Decimal(purchase),
 20 |                     purchase_date=date(2026, 11, 1), condition="Used - good")
 21 |         db.session.add(item)
 22 |         db.session.flush()
 23 |         if platform_name:
 24 |             platform = db.session.scalar(db.select(Platform).filter_by(name=platform_name))
 25 |             db.session.add(Sale(item_id=item.id, platform_id=platform.id,
 26 |                                 sale_price=Decimal(price), fee_percentage=platform.fee_percentage,
 27 |                                 shipping_cost=Decimal(shipping), sale_date=date.fromisoformat(sold_on)))
 28 |     db.session.commit()
```

- Lines 1–6: Import date, Decimal, all models needed for demo rows, and the shared db session.
- Lines 7–13: Define four representative records: profitable sneakers, profitable hoodie, loss-making headphones, and an unsold collectible. Amount/date strings keep the fixture deterministic and exact.
- Lines 14–17: For each example SELECT an item with its dedicated demo name. Skip existing items entirely so reruns preserve user edits and do not recreate an intentionally deleted sale.
- Lines 18–22: Find the seeded category; create a new exact-cost item with fixed purchase date/condition, add it, and flush to obtain its primary key without committing yet.
- Lines 23–27: For a sold example, find its platform and INSERT a Sale using its current default as the snapshot, exact price/shipping, and fixed sale date.
- Lines 28–28: Commit all new demo item/sale changes in one transaction. The CLI catches database failures and rolls back this batch; lookup seeding is a preceding separately committed operation.

#### backend/tests/test_demo.py

Final demo-loader regression test; uses the same isolated PostgreSQL fixture and real Flask CLI commands.

```text
  1 | import unittest
  2 | from decimal import Decimal
  3 | 
  4 | import test_items
  5 | from backend.models import Item, Platform, Sale, db
  6 | 
  7 | 
  8 | class DemoTests(unittest.TestCase):
  9 |     setUp = test_items.InventoryTests.setUp
 10 |     tearDown = test_items.InventoryTests.tearDown
 11 | 
 12 |     def test_repeatable_demo_preserves_user_changes(self):
 13 |         runner = self.app.test_cli_runner()
 14 |         self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
 15 |         self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
 16 |         self.assertEqual(len(db.session.scalars(db.select(Item)).all()), 6)
 17 |         self.assertEqual(len(db.session.scalars(db.select(Sale)).all()), 3)
 18 |         item = db.session.scalar(db.select(Item).filter_by(name='Vendalyt demo — sneakers'))
 19 |         self.assertEqual(item.sale.sale_price, Decimal('160'))
 20 |         sale_id = item.sale.id
 21 |         item.sale.sale_price = Decimal('200')
 22 |         platform = db.session.get(Platform, item.sale.platform_id)
 23 |         platform.fee_percentage = Decimal('50')
 24 |         db.session.commit()
 25 |         self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
 26 |         self.assertEqual(db.session.get(Sale, sale_id).sale_price, Decimal('200'))
 27 |         self.assertEqual(db.session.get(Sale, sale_id).fee_percentage, Decimal('10'))
 28 |         db.session.delete(db.session.get(Sale, sale_id))
 29 |         db.session.commit()
 30 |         self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
 31 |         self.assertIsNone(db.session.get(Item, item.id).sale)
```

- Lines 1–7: Import unittest/Decimal, the fixture module, and models/session.
- Lines 8–11: Reuse isolated setup/teardown to avoid modifying real demo/user data.
- Lines 12–19: Run demo-data twice, require six items/three sales (two original samples plus four new examples), and locate the canonical sneakers sale.
- Lines 20–27: Edit the saved price to $200 and platform default to 50%; commit and rerun demo-data. Require the user price stays $200 and historical snapshot stays 10%.
- Lines 28–31: Delete that demo sale, rerun demo-data, and require the existing item remains unsold. This catches unwanted automatic sale recreation.

#### frontend/src/pages/Inventory.jsx

Controller for inventory and sales. App mounts this page; it fetches through api.js and passes data/callbacks to ItemForm, ItemTable, SaleForm, and SalesTable.

```text
  1 | import { useEffect, useState } from 'react'
  2 | import { api } from '../api'
  3 | import ItemForm from '../components/ItemForm'
  4 | import ItemTable from '../components/ItemTable'
  5 | import SaleForm from '../components/SaleForm'
  6 | import SalesTable from '../components/SalesTable'
  7 | 
  8 | function fetchInventory(signal) {
  9 |   return Promise.all([api('/items', { signal }), api('/categories', { signal }), api('/platforms', { signal }), api('/sales', { signal })])
 10 | }
 11 | 
 12 | export default function Inventory() {
 13 |   const [items, setItems] = useState([])
 14 |   const [categories, setCategories] = useState([])
 15 |   const [loading, setLoading] = useState(true)
 16 |   const [busy, setBusy] = useState(false)
 17 |   const [error, setError] = useState('')
 18 |   const [message, setMessage] = useState('')
 19 |   const [form, setForm] = useState(null)
 20 |   const [sales, setSales] = useState([])
 21 |   const [platforms, setPlatforms] = useState([])
 22 |   const [saleForm, setSaleForm] = useState(null)
 23 |   async function refresh() {
 24 |     const [nextItems, nextCategories, nextPlatforms, nextSales] = await fetchInventory()
 25 |     setItems(nextItems)
 26 |     setCategories(nextCategories)
 27 |     setPlatforms(nextPlatforms)
 28 |     setSales(nextSales)
 29 |   }
 30 |   useEffect(() => {
 31 |     const controller = new AbortController()
 32 |     fetchInventory(controller.signal).then(([nextItems, nextCategories, nextPlatforms, nextSales]) => {
 33 |       setItems(nextItems)
 34 |       setCategories(nextCategories)
 35 |       setPlatforms(nextPlatforms)
 36 |       setSales(nextSales)
 37 |     }).catch((failure) => {
 38 |       if (failure.name !== 'AbortError') setError(failure.message)
 39 |     }).finally(() => {
 40 |       if (!controller.signal.aborted) setLoading(false)
 41 |     })
 42 |     return () => controller.abort()
 43 |   }, [])
 44 |   async function reload() {
 45 |     setLoading(true)
 46 |     setError('')
 47 |     try { await refresh() } catch (failure) { setError(failure.message) }
 48 |     finally { setLoading(false) }
 49 |   }
 50 |   async function mutate(path, method, body, confirmation) {
 51 |     setBusy(true)
 52 |     setError('')
 53 |     setMessage('')
 54 |     let saved = false
 55 |     try {
 56 |       await api(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) })
 57 |       saved = true
 58 |       setForm(null)
 59 |       setSaleForm(null)
 60 |       setMessage(confirmation)
 61 |       await refresh()
 62 |     } catch (failure) {
 63 |       setError(saved ? `Your change was saved, but the list could not refresh. ${failure.message} Use Refresh to reload it.` : failure.message)
 64 |     } finally { setBusy(false) }
 65 |   }
 66 |   function save(values) {
 67 |     mutate(form.item ? `/items/${form.item.id}` : '/items', form.item ? 'PUT' : 'POST', values, form.item ? 'Item updated.' : 'Item added.')
 68 |   }
 69 |   function remove(item) {
 70 |     if (window.confirm(`Delete “${item.name}”? This cannot be undone.`)) {
 71 |       mutate(`/items/${item.id}`, 'DELETE', null, 'Item deleted.')
 72 |     }
 73 |   }
 74 |   function openSale(sale = null, itemId = '') {
 75 |     setForm(null)
 76 |     setSaleForm({ sale, itemId })
 77 |     setMessage('')
 78 |   }
 79 |   function saveSale(values) {
 80 |     const sale = saleForm.sale
 81 |     mutate(sale ? `/sales/${sale.id}` : '/sales', sale ? 'PUT' : 'POST', values, sale ? 'Sale updated.' : 'Sale recorded.')
 82 |   }
 83 |   function removeSale(sale) {
 84 |     if (window.confirm(`Delete the sale for “${sale.item_name}”? The item will become unsold.`)) {
 85 |       mutate(`/sales/${sale.id}`, 'DELETE', null, 'Sale deleted. Item is unsold again.')
 86 |     }
 87 |   }
 88 |   return (
 89 |     <>
 90 |       <header className="page-header">
 91 |         <div><p className="eyebrow">YOUR RESELLING WORKSPACE</p><h1>Inventory</h1><p className="muted">Every find, organized. Every purchase, accounted for.</p></div>
 92 |         <button className="primary" disabled={loading || busy || categories.length === 0} onClick={() => { setSaleForm(null); setForm({ item: null }); setMessage(''); }}>+ Add item</button>
 93 |       </header>
 94 |       <div className="section-actions"><button disabled={loading || busy || !platforms.length || !items.some((item) => item.status === 'unsold')} onClick={() => openSale()}>Record a sale</button></div>
 95 |       {error && <div className="notice error" role="alert">{error}</div>}
 96 |       {message && <div className="notice success" role="status">{message}</div>}
 97 |       {form && <ItemForm key={form.item?.id ?? 'new'} item={form.item} categories={categories} busy={busy} onSave={save} onCancel={() => setForm(null)} />}
 98 |       {saleForm && <SaleForm key={saleForm.sale?.id ?? `new-${saleForm.itemId}`} sale={saleForm.sale} itemId={saleForm.itemId} items={items} platforms={platforms} busy={busy} onSave={saveSale} onCancel={() => setSaleForm(null)} />}
 99 |       <section className="panel" aria-labelledby="inventory-title" aria-busy={loading || busy}>
100 |         <div className="panel-heading"><div><h2 id="inventory-title">Your items <span className="count">{items.length}</span></h2><p className="muted">Purchase details and current availability.</p></div><button disabled={loading || busy} onClick={reload}>Refresh</button></div>
101 |         {loading ? <p className="empty" role="status">Loading your inventory…</p> : error && items.length === 0 ? <p className="empty">Inventory could not be loaded. Use Refresh to try again.</p> : <ItemTable items={items} busy={busy} onEdit={(item) => { setSaleForm(null); setForm({ item }); setMessage(''); }} onRecordSale={(item) => openSale(null, item.id)} onDelete={remove} />}
102 |       </section>
103 |       <section className="panel" aria-labelledby="sales-title"><div className="panel-heading"><div><h2 id="sales-title">Sales</h2><p className="muted">Your completed sales and actual profit.</p></div></div>
104 |         {loading ? <p className="empty">Loading sales…</p> : error && !sales.length ? <p className="empty">Sales could not be loaded. Use Refresh to try again.</p> : <SalesTable sales={sales} busy={busy} onEdit={(sale) => openSale(sale)} onDelete={removeSale} />}
105 |       </section>
106 |     </>
107 |   )
108 | }
```

- Lines 1–7: Import React hooks, the API helper, and four presentational/form components.
- Lines 8–11: Fetch items, categories, platforms, and sales in parallel with the optional abort signal. Promise.all requires all resources before accepting a refreshed view.
- Lines 12–22: Initialize record/lookup arrays, loading/busy state, error/success notices, and separate item/sale form selections. Null selection means closed.
- Lines 23–29: Refetch all four resources and replace authoritative state arrays. Never fabricate updated financial records locally.
- Lines 30–43: Load all four resources on mount; assign state only from resolved requests, suppress AbortError, expose other failures, and clear loading only if not aborted. Cleanup cancels requests, including StrictMode remounts.
- Lines 44–49: Refresh button sets loading, clears the previous error, reloads data, reports failures, and always releases loading.
- Lines 50–54: Prepare an API mutation: mark busy, clear notices, and track whether the write has succeeded.
- Lines 55–61: Send the requested method with JSON only when a body exists. Mark a successful write, close both forms, announce confirmation, and refetch database state.
- Lines 62–65: Distinguish a rejected write from a successful write whose refresh failed; advise Refresh for the latter so a user does not submit a duplicate. Always release busy.
- Lines 66–68: Choose inventory POST or PUT from the form selection and send the complete values with matching success text.
- Lines 69–73: Confirm irreversible item deletion in the browser before issuing DELETE; cancellation makes no request.
- Lines 74–82: Close item editing, choose new/existing sale mode and optional row item, clear stale success text, and route sale saves to POST or PUT.
- Lines 83–87: Confirm sale deletion and explain that the item becomes unsold, then issue DELETE with an appropriate confirmation.
- Lines 88–94: Render the inventory heading and Add action; opening add mode closes sale editing and clears stale success. Render the top Record a sale button only as enabled when an unsold item/platform is available.
- Lines 95–98: Render error alerts and success live regions. Mount ItemForm or SaleForm only when selected; keys reset controlled state when switching records. Pass current lookups, pending state, and callbacks.
- Lines 99–102: Render labeled inventory panel with aria-busy, current count, Refresh, loading/error/empty states, and ItemTable. Edit and Sell callbacks select the relevant form; Delete uses confirmation.
- Lines 103–108: Render completed sales with loading state and SalesTable callbacks. The final Phase 5 version also distinguishes load failure from a genuinely empty sales list. Close the page JSX/component.

#### frontend/index.html

Vite HTML entry. Phase 5 changes the browser title from the inventory-only name to the full resale workspace.

```text
  1 | <!doctype html>
  2 | <html lang="en">
  3 |   <head>
  4 |     <meta charset="UTF-8" />
  5 |     <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  6 |     <meta name="description" content="Vendalyt — track inventory, understand profit, sell smarter." />
  7 |     <title>Vendalyt | Resale workspace</title>
  8 |   </head>
  9 |   <body>
 10 |     <div id="root"></div>
 11 |     <script type="module" src="/src/main.jsx"></script>
 12 |   </body>
 13 | </html>
```

- Lines 1–8: Declare HTML5/English, UTF-8, mobile viewport, product description, and the full workspace title.
- Lines 9–13: Create the React mount node and load existing main.jsx as an ES module, then close the document.

#### frontend/tests/inventory.browser.cjs

Documentation and runnable instructions; read by the user and not imported by the app.

```text
  1 | const assert = require('node:assert/strict')
  2 | const { spawnSync } = require('node:child_process')
  3 | const { resolve } = require('node:path')
  4 | const { chromium } = require('playwright')
  5 | 
  6 | async function main() {
  7 |   const browser = await chromium.launch({ channel: 'chrome', headless: true })
  8 |   const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  9 |   const errors = []
 10 |   page.on('pageerror', (error) => errors.push(error.message))
 11 |   const base = process.env.VENDALYT_TEST_URL || 'http://127.0.0.1:5173'
 12 |   const name = `Browser test ${Date.now()}`
 13 |   let itemId
 14 |   function checkDatabase(expectedName) {
 15 |     const result = spawnSync('backend/.venv/bin/python', ['-c', `
 16 | import sys
 17 | from backend.app import create_app
 18 | from backend.models import Item, db
 19 | with create_app().app_context():
 20 |     item = db.session.get(Item, int(sys.argv[1]))
 21 |     if sys.argv[2]:
 22 |         assert item is not None and item.name == sys.argv[2]
 23 |         assert str(item.purchase_price) == sys.argv[3]
 24 |     else:
 25 |         assert item is None
 26 | `, String(itemId), expectedName, expectedName === name ? '100.10' : '42.25'], { cwd: resolve(__dirname, '../..'), encoding: 'utf8' })
 27 |     assert.equal(result.status, 0, result.stderr)
 28 |   }
 29 |   try {
 30 |     await page.goto(`${base}/#inventory`)
 31 |     await page.getByRole('button', { name: '+ Add item', exact: true }).waitFor()
 32 |     const categoriesResponse = await page.request.get(`${base}/api/categories`)
 33 |     assert.equal(categoriesResponse.status(), 200)
 34 |     const categories = await categoriesResponse.json()
 35 |     assert.ok(categories.length > 0)
 36 |     await page.getByRole('button', { name: '+ Add item', exact: true }).click()
 37 |     const optionNames = await page.locator('#category_id option').allTextContents()
 38 |     assert.deepEqual(optionNames.slice(1), categories.map((category) => category.name))
 39 |     await page.getByLabel('Item name', { exact: true }).fill(name)
 40 |     await page.getByLabel('Category', { exact: true }).selectOption(String(categories[0].id))
 41 |     await page.getByLabel('Purchase price ($)', { exact: true }).fill('100.10')
 42 |     await page.getByLabel('Purchase date', { exact: true }).fill('2026-11-01')
 43 |     await page.getByLabel('Condition', { exact: true }).fill('Used - good')
 44 |     const created = page.waitForResponse((response) => response.url().endsWith('/api/items') && response.request().method() === 'POST')
 45 |     await page.getByRole('button', { name: 'Add item', exact: true }).click()
 46 |     const creation = await created
 47 |     assert.equal(creation.status(), 201)
 48 |     itemId = (await creation.json()).id
 49 |     await page.getByRole('status').filter({ hasText: 'Item added.' }).waitFor()
 50 |     await page.getByRole('button', { name: `Edit ${name}`, exact: true }).waitFor()
 51 |     checkDatabase(name)
 52 |     await page.reload()
 53 |     await page.getByRole('button', { name: `Edit ${name}`, exact: true }).click()
 54 |     assert.equal(await page.getByLabel('Purchase price ($)', { exact: true }).inputValue(), '100.10')
 55 |     await page.getByLabel('Item name', { exact: true }).fill(`${name} edited`)
 56 |     await page.getByLabel('Purchase price ($)', { exact: true }).fill('42.25')
 57 |     await page.getByRole('button', { name: 'Save changes', exact: true }).click()
 58 |     await page.getByRole('status').filter({ hasText: 'Item updated.' }).waitFor()
 59 |     await page.getByRole('button', { name: `Edit ${name} edited`, exact: true }).waitFor()
 60 |     checkDatabase(`${name} edited`)
 61 |     await page.reload()
 62 |     await page.getByRole('button', { name: `Delete ${name} edited`, exact: true }).waitFor()
 63 |     page.once('dialog', (dialog) => dialog.dismiss())
 64 |     await page.getByRole('button', { name: `Delete ${name} edited`, exact: true }).click()
 65 |     assert.equal(await page.getByRole('button', { name: `Edit ${name} edited`, exact: true }).count(), 1)
 66 |     page.once('dialog', (dialog) => dialog.accept())
 67 |     await page.getByRole('button', { name: `Delete ${name} edited`, exact: true }).click()
 68 |     await page.getByRole('status').filter({ hasText: 'Item deleted.' }).waitFor()
 69 |     await page.getByRole('button', { name: `Edit ${name} edited`, exact: true }).waitFor({ state: 'detached' })
 70 |     checkDatabase('')
 71 |     itemId = undefined
 72 |     await page.setViewportSize({ width: 390, height: 844 })
 73 |     assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true)
 74 |     await page.route('**/api/items', (route) => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Test database unavailable' }) }))
 75 |     await page.getByRole('button', { name: 'Refresh', exact: true }).click()
 76 |     await page.getByRole('alert').filter({ hasText: 'Test database unavailable' }).waitFor()
 77 |     await page.unroute('**/api/items')
 78 |     await page.getByRole('button', { name: 'Refresh', exact: true }).click()
 79 |     await page.getByRole('alert').waitFor({ state: 'detached' })
 80 |     assert.deepEqual(errors, [])
 81 |     console.log('PASS: dynamic dropdown, browser CRUD, reload persistence, independent SQL checks, cancel/confirm delete, mobile overflow, error/retry, no page errors.')
 82 |   } finally {
 83 |     if (itemId) await page.request.delete(`${base}/api/items/${itemId}`)
 84 |     await browser.close()
 85 |   }
 86 | }
 87 | 
 88 | main().catch((error) => { console.error(error); process.exitCode = 1 })
```

- Lines 1–4: Import Node strict assertions, subprocess execution, path resolution, and Playwright chromium. Playwright is installed outside the app; .cjs selects CommonJS despite the frontend module package setting.
- Lines 5–13: Declare async main, launch headless installed Chrome, create a desktop page, record pageerror events, choose an overridable local URL, create a unique test name, and retain a future item ID for cleanup.
- Lines 14–20: Declare a database verification helper. Start the project Python interpreter in the workspace root, import the real app/models, open an application context, and load the item by primary key using an independent PostgreSQL connection.
- Lines 21–28: In Python, assert expected name/price or absence after deletion. Pass values as subprocess arguments rather than shell interpolation. Capture UTF-8 output and fail the test if the independent check exits unsuccessfully.
- Lines 29–35: Navigate to Vite, wait for Add, request categories through the real proxy, and assert a successful nonempty lookup response. The entry URL now explicitly selects #inventory because the finished app defaults to Dashboard.
- Lines 36–43: Open the actual form; compare its option names with database API output. Fill name, category ID, price, date, and condition through accessible labels.
- Lines 44–51: Register a POST response listener before clicking Submit to avoid a race, require HTTP 201, retain the created ID, wait for success and its Edit button, then independently verify persisted name and price.
- Lines 52–60: Reload the page, open Edit through its accessible button name, check the loaded price, change name/price, save, wait for the new row, and confirm the updated values from PostgreSQL.
- Lines 61–71: Reload again, cancel the first deletion and confirm the row remains, accept a second deletion, wait for confirmation and row removal, verify database absence, and clear the cleanup ID.
- Lines 72–79: Switch to a 390-pixel viewport and assert no document-level horizontal overflow. Deliberately mock only the list endpoint to return JSON 503, verify the displayed alert, remove the mock, and refresh to verify recovery.
- Lines 80–85: Require no browser page errors and print the passing-workflow summary. In finally, attempt to delete only this test’s item if it remains and close Chrome.
- Lines 86–88: Close main; report unexpected failures and set a nonzero process exit code so the test command accurately fails.

#### frontend/tests/workflow.browser.cjs

Full Chrome acceptance test using real APIs and uniquely named records. Real sale/report mutations are cleaned up in finally; it does not reset other records.

```text
  1 | const assert = require('node:assert/strict')
  2 | const { chromium } = require('playwright')
  3 | 
  4 | async function main() {
  5 |   const browser = await chromium.launch({ channel: 'chrome', headless: true })
  6 |   const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  7 |   const base = process.env.VENDALYT_TEST_URL || 'http://127.0.0.1:5173'
  8 |   const errors = []
  9 |   page.on('pageerror', (error) => errors.push(error.message))
 10 |   const name = `Full workflow ${Date.now()}`
 11 |   let itemId
 12 |   let saleId
 13 |   async function get(path) {
 14 |     const response = await page.request.get(`${base}/api${path}`)
 15 |     assert.equal(response.status(), 200)
 16 |     return response.json()
 17 |   }
 18 |   async function navigate(label) {
 19 |     await page.getByRole('link', { name: label, exact: true }).click()
 20 |     await page.getByRole('heading', { name: label === 'Inventory & Sales' ? 'Inventory' : label, exact: true }).waitFor()
 21 |   }
 22 |   async function reportProfit(expected) {
 23 |     await navigate('Analytics')
 24 |     const row = page.getByRole('row').filter({ hasText: name })
 25 |     await row.waitFor()
 26 |     assert.ok((await row.innerText()).includes(`$${expected}`))
 27 |   }
 28 |   try {
 29 |     await page.goto(`${base}/#inventory`)
 30 |     const baseline = await get('/reports/summary')
 31 |     const categories = await get('/categories')
 32 |     const platforms = await get('/platforms')
 33 |     const platform = platforms.find((entry) => entry.fee_percentage === '10.00')
 34 |     assert.ok(platform, 'A 10% example platform is needed for the $34 demo check.')
 35 |     await page.getByRole('button', { name: '+ Add item', exact: true }).click()
 36 |     await page.getByLabel('Item name', { exact: true }).fill(name)
 37 |     await page.getByLabel('Category', { exact: true }).selectOption(String(categories[0].id))
 38 |     await page.getByLabel('Purchase price ($)', { exact: true }).fill('100.00')
 39 |     await page.getByLabel('Purchase date', { exact: true }).fill('2026-11-01')
 40 |     await page.getByLabel('Condition', { exact: true }).fill('Good')
 41 |     const created = page.waitForResponse((response) => response.url().endsWith('/api/items') && response.request().method() === 'POST')
 42 |     await page.getByRole('button', { name: 'Add item', exact: true }).click()
 43 |     itemId = (await (await created).json()).id
 44 |     await page.getByRole('button', { name: `Record sale for ${name}`, exact: true }).click()
 45 |     const optionNames = await page.locator('#sale-platform option').allTextContents()
 46 |     assert.deepEqual(optionNames.slice(1), platforms.map((entry) => entry.name))
 47 |     await page.getByLabel('Platform', { exact: true }).selectOption(String(platform.id))
 48 |     await page.getByLabel('Sale price ($)', { exact: true }).fill('160.00')
 49 |     await page.getByLabel('Shipping cost ($)', { exact: true }).fill('10.00')
 50 |     await page.getByLabel('Sale date', { exact: true }).fill('2026-11-02')
 51 |     const recorded = page.waitForResponse((response) => response.url().endsWith('/api/sales') && response.request().method() === 'POST')
 52 |     await page.getByRole('button', { name: 'Record sale', exact: true }).click()
 53 |     const sale = await (await recorded).json()
 54 |     saleId = sale.id
 55 |     assert.equal(sale.net_profit, '34.00')
 56 |     await page.getByRole('button', { name: `Edit sale for ${name}`, exact: true }).waitFor()
 57 |     const summary = await get('/reports/summary')
 58 |     assert.equal(Number(summary.net_profit) - Number(baseline.net_profit), 34)
 59 |     await navigate('Dashboard')
 60 |     await page.getByRole('heading', { name: 'Recent sales', exact: true }).waitFor()
 61 |     assert.ok((await page.locator('.metric').filter({ hasText: 'Net realized profit' }).innerText()).includes(new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(summary.net_profit)))
 62 |     await reportProfit('34.00')
 63 |     await page.getByLabel('Platform', { exact: true }).selectOption(String(platform.id))
 64 |     await page.getByLabel('Category', { exact: true }).selectOption(String(categories[0].id))
 65 |     await page.getByLabel('Start date', { exact: true }).fill('2026-11-02')
 66 |     await page.getByLabel('End date', { exact: true }).fill('2026-11-02')
 67 |     const filtered = page.waitForResponse((response) => response.url().includes('/api/reports/profit?') && response.url().includes('start_date='))
 68 |     await page.getByRole('button', { name: 'Apply filters', exact: true }).click()
 69 |     const report = await (await filtered).json()
 70 |     assert.equal(report.sales.find((entry) => entry.id === saleId).net_profit, '34.00')
 71 |     await page.getByRole('row').filter({ hasText: name }).waitFor()
 72 |     await page.getByRole('button', { name: 'Reset filters', exact: true }).click()
 73 |     await page.getByRole('row').filter({ hasText: name }).waitFor()
 74 |     assert.equal(await page.getByLabel('Start date', { exact: true }).inputValue(), '')
 75 |     await navigate('Inventory & Sales')
 76 |     await page.getByRole('button', { name: `Edit sale for ${name}`, exact: true }).click()
 77 |     await page.getByLabel('Sale price ($)', { exact: true }).fill('200.00')
 78 |     await page.getByRole('button', { name: 'Save sale', exact: true }).click()
 79 |     await page.getByRole('status').filter({ hasText: 'Sale updated.' }).waitFor()
 80 |     await reportProfit('70.00')
 81 |     await page.reload()
 82 |     await page.getByRole('row').filter({ hasText: name }).waitFor()
 83 |     assert.ok((await page.getByRole('row').filter({ hasText: name }).innerText()).includes('$70.00'))
 84 |     await navigate('Inventory & Sales')
 85 |     page.once('dialog', (dialog) => dialog.accept())
 86 |     await page.getByRole('button', { name: `Delete sale for ${name}`, exact: true }).click()
 87 |     await page.getByRole('button', { name: `Record sale for ${name}`, exact: true }).waitFor()
 88 |     saleId = undefined
 89 |     await navigate('Analytics')
 90 |     await page.getByRole('heading', { name: 'Profitability report', exact: true }).waitFor()
 91 |     assert.equal(await page.getByRole('row').filter({ hasText: name }).count(), 0)
 92 |     assert.equal((await get('/reports/summary')).net_profit, baseline.net_profit)
 93 |     await page.getByLabel('Start date', { exact: true }).fill('2099-01-01')
 94 |     await page.getByRole('button', { name: 'Apply filters', exact: true }).click()
 95 |     await page.getByText('No sales match these filters.', { exact: false }).waitFor()
 96 |     await page.setViewportSize({ width: 390, height: 844 })
 97 |     assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true)
 98 |     await navigate('Dashboard')
 99 |     await page.getByRole('heading', { name: 'Recent sales', exact: true }).waitFor()
100 |     assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true)
101 |     await page.setViewportSize({ width: 1440, height: 1000 })
102 |     await page.screenshot({ path: "/private/tmp/vendalyt-dashboard.png", fullPage: true })
103 |     assert.deepEqual(errors, [])
104 |     console.log('PASS: sale CRUD, dynamic platforms, dashboard totals, filters/reset, $34→$70 report update, reload persistence, deletion restores unsold/report, empty result, mobile layout, no page errors.')
105 |   } finally {
106 |     if (saleId) await page.request.delete(`${base}/api/sales/${saleId}`)
107 |     if (itemId) await page.request.delete(`${base}/api/items/${itemId}`)
108 |     await browser.close()
109 |   }
110 | }
111 | main().catch((error) => { console.error(error); process.exitCode = 1 })
```

- Lines 1–12: Import strict assertions/Playwright. Launch installed Chrome with a desktop page, select local test URL, capture page errors, create a unique item name, and retain IDs for cleanup.
- Lines 13–17: GET a real /api endpoint and require HTTP 200 before parsing its JSON.
- Lines 18–21: Click the exact navigation link, then wait for the target page heading so old tables cannot satisfy assertions during a hash-navigation transition.
- Lines 22–27: Navigate to Analytics, locate the uniquely named report row, wait for it, and assert the expected displayed dollar profit.
- Lines 28–34: Open Inventory, fetch baseline summary/lookups, and require an illustrative 10% platform for the deterministic $34 example.
- Lines 35–43: Create a $100 item through real UI labels, listen before submission for POST completion, and retain its generated primary key.
- Lines 44–50: Open its sale form, compare platform options with the lookup API, select the 10% platform, and fill $160 revenue/$10 shipping/date.
- Lines 51–58: Listen for real sale POST, submit, retain sale ID, require $34 calculated profit and the new row, then compare aggregate profit to the baseline through the real summary endpoint.
- Lines 59–62: Check Dashboard rendered summary data and that its profit metric matches the API. Navigate to Analytics and require the $34 row.
- Lines 63–71: Select platform/category and inclusive same-day start/end filters. Register a response wait before Apply, then require the same sale/$34 profit in the filtered API response and rendered row.
- Lines 72–83: Reset filters, verify the start control clears, navigate to sales editing, change revenue to $200, save, and require a newly queried $70 Analytics row that survives reload.
- Lines 84–92: Confirm sale deletion, wait for the unsold Sell action, return to Analytics and require the row absent. Summary profit must equal the original baseline again.
- Lines 93–100: Apply a future start date to verify the empty-results message. Check document overflow at 390px for Analytics and Dashboard.
- Lines 101–104: Restore desktop viewport, capture a temporary dashboard screenshot for visual inspection, require no browser page errors, and print the passing workflow summary.
- Lines 105–111: Delete only this test sale/item if still present and close Chrome. Report thrown failures and set a nonzero process exit code.

#### README.md

Documentation and runnable instructions; read by the user and not imported by the app.

```text
  1 | # Vendalyt
  2 | 
  3 | Track inventory. Understand profit. Sell smarter.
  4 | 
  5 | A local React/Vite + Flask/SQLAlchemy + PostgreSQL resale inventory and
  6 | profitability application for Purdue CS 348. All five development phases are
  7 | implemented. Original Stage 1 examples are preserved in `archive/stage-1/`.
  8 | 
  9 | ## Run it on this computer
 10 | 
 11 | From a terminal in the project folder:
 12 | 
 13 | ```sh
 14 | python3 run.py
 15 | ```
 16 | 
 17 | Open **http://127.0.0.1:5173**. The launcher uses `backend/.venv`, starts the
 18 | project-local PostgreSQL server if needed, verifies database access, and starts
 19 | Flask on port 5001 and Vite on port 5173. Wait for **Vendalyt is ready**.
 20 | Press **Ctrl+C once** to stop Flask and Vite. PostgreSQL stays running and data
 21 | remains saved. No dependency installation, database reset, or reseeding happens
 22 | at startup. Run the same command next time. If a port is occupied, stop the old
 23 | server first; the launcher will not terminate somebody else's process.
 24 | 
 25 | The dependencies, database, and `.env` already exist in this workspace.
 26 | The launcher supports the configured local cluster and can also use an already
 27 | running PostgreSQL database from DATABASE_URL. It does not initialize new clusters.
 28 | 
 29 | ## Separate phase documentation
 30 | 
 31 | - [Phase 1: setup/schema](docs/phase-1-walkthrough.md)
 32 | - [Phase 2: inventory CRUD](docs/phase-2-walkthrough.md)
 33 | - [Phase 3: sales and financial calculations](docs/phase-3-walkthrough.md)
 34 | - [Phase 4: dashboard and filtered reports](docs/phase-4-walkthrough.md)
 35 | - [Phase 5: integration, launcher, and readiness](docs/phase-5-walkthrough.md)
 36 | - [Professor demo and interview preparation](docs/demo-guide.md)
 37 | 
 38 | Each walkthrough includes full numbered source, explanations, integration/data
 39 | flow, decisions, test evidence, and limitations. Phase 3/4 source snapshots under
 40 | `docs/phase-3/source` and `docs/phase-4/source` preserve the exact intermediate
 41 | versions; edit the active backend/frontend files, not those historical copies.
 42 | 
 43 | ## First-time setup on another Mac
 44 | 
 45 | Prerequisites: Python 3.13, Node.js 22.12+ (22.23.3 tested), npm, PostgreSQL 17.
 46 | From the project root:
 47 | 
 48 | ```sh
 49 | python3 -m venv backend/.venv
 50 | backend/.venv/bin/python -m pip install -r backend/requirements.txt
 51 | cd frontend
 52 | npm ci
 53 | cd ..
 54 | brew install postgresql@17
 55 | /opt/homebrew/opt/postgresql@17/bin/initdb -D .pgdata --auth-local=trust --auth-host=reject --encoding=UTF8 --locale=C
 56 | /opt/homebrew/opt/postgresql@17/bin/pg_ctl -D .pgdata -l .pgdata/server.log -o "-p 5433 -k /private/tmp -h ''" start
 57 | /opt/homebrew/opt/postgresql@17/bin/createdb -h /private/tmp -p 5433 vendalyt
 58 | cp backend/.env.example backend/.env
 59 | backend/.venv/bin/flask --app backend.app:create_app init-db
 60 | backend/.venv/bin/flask --app backend.app:create_app seed
 61 | python3 run.py
 62 | ```
 63 | 
 64 | **Skip creation steps for resources that already exist. Never reinitialize an
 65 | existing database cluster.** `init-db` creates missing tables but does not migrate
 66 | existing definitions. `.env` loads without overriding existing shell variables;
 67 | never commit credentials, `.env`, `.pgdata`, or dependency folders. This workspace
 68 | currently has no Git repository; no commit or GitHub publication was performed.
 69 | 
 70 | The local cluster listens only on a Unix socket, not TCP. Its trust authentication
 71 | is appropriate only for this single-user course setup: other local OS users may
 72 | connect. Shared environments need restricted roles and password authentication.
 73 | 
 74 | ## Optional demo records
 75 | 
 76 | With PostgreSQL running, from the project root:
 77 | 
 78 | ```sh
 79 | backend/.venv/bin/flask --app backend.app:create_app demo-data
 80 | ```
 81 | 
 82 | Adds three representative sales (profitable sneakers, profitable clothing, and
 83 | a loss-making electronics sale) plus an unsold collectible. The default seed
 84 | also provides two unsold items. Fees are **illustrative configurable examples**,
 85 | not current marketplace fee schedules. Repeating the command preserves existing
 86 | item/sale edits and does not recreate a deleted sale on an existing demo item.
 87 | Deleting the whole demo item allows the command to recreate it later. Seed/demo
 88 | loading is explicit, not automatic on every launch.
 89 | 
 90 | ## App workflow
 91 | 
 92 | - **Dashboard:** revenue, net realized profit, unsold inventory value, sold count,
 93 |   recent sales, average sale margin, and profit grouped by platform/category.
 94 | - **Inventory & Sales:** add/edit/delete purchases; record/edit/delete sales.
 95 |   Category and platform options come from PostgreSQL. Sold items cannot be
 96 |   deleted until their sale is explicitly deleted. Sale deletion restores unsold.
 97 | - **Analytics:** combine platform, category, and inclusive sale-date filters;
 98 |   Apply fetches a new report; Reset clears filters and reloads. Return here after
 99 |   an edit to see current PostgreSQL results. Empty results show zero totals.
100 | 
101 | ## API contract
102 | 
103 | All endpoints use JSON; monetary/percentage outputs are two-decimal strings,
104 | dates are YYYY-MM-DD, and IDs/counts are integers. Empty DELETE success is 204.
105 | 
106 | | Method | Endpoint | Success |
107 | | --- | --- | --- |
108 | | GET | /api/health | 200 connectivity status; 503 when unavailable |
109 | | GET | /api/categories | 200 array of {id, name} |
110 | | GET | /api/platforms | 200 array of {id, name, fee_percentage} |
111 | | GET | /api/items | 200 inventory array, descending ID |
112 | | POST | /api/items | 201 created item |
113 | | PUT | /api/items/<id> | 200 updated item |
114 | | DELETE | /api/items/<id> | 204 empty response |
115 | | GET | /api/sales | 200 sales array, descending sale date/ID |
116 | | POST | /api/sales | 201 created sale with calculated financials |
117 | | PUT | /api/sales/<id> | 200 updated sale with financials |
118 | | DELETE | /api/sales/<id> | 204 empty response |
119 | | GET | /api/reports/profit | 200 {sales: [...], totals: {...}} |
120 | | GET | /api/reports/summary | 200 dashboard totals, recent_sales, by_platform, by_category |
121 | 
122 | POST/PUT require Content-Type: application/json and exactly their editable fields:
123 | 
124 | ```json
125 | {"name":"Example sneakers","category_id":3,"purchase_price":"100.00","purchase_date":"2026-11-01","condition":"Used - good"}
126 | ```
127 | 
128 | ```json
129 | {"item_id":1,"platform_id":1,"sale_price":"160.00","shipping_cost":"10.00","sale_date":"2026-11-02"}
130 | ```
131 | 
132 | Use real lookup/item IDs. PUT requires the full editable representation. Item
133 | name/condition are trimmed, nonblank text with maximum lengths 160/80. IDs must
134 | be positive JSON integers. Money must be finite, nonnegative, at most 99999999.99,
135 | and have at most two decimal places; price strings are preferred. Dates must be
136 | real calendar dates. A sale cannot precede purchase; editing purchase date cannot
137 | move it after an existing sale. A sale's item cannot be reassigned; delete and
138 | record the correct sale instead. Duplicate sales return 409.
139 | 
140 | Sale creation snapshots the platform's current fee. Editing on the same platform
141 | preserves the snapshot even if its default changes. Selecting another platform
142 | snapshots that platform's current default. Client-supplied fee overrides are
143 | rejected. Item output includes category_name and derived status; sale output
144 | includes item/category/platform names, purchase price, fee percentage, platform
145 | fee, net profit, and margin. Reports use current item purchase costs/categories.
146 | 
147 | Profit report query parameters: platform_id, category_id, start_date, end_date.
148 | All are optional and combined with AND. Dates filter sale_date inclusively.
149 | Repeated/unknown parameters, invalid IDs/dates, and reversed ranges return 400.
150 | Valid nonexistent filter IDs return an empty result.
151 | 
152 | Errors use {"error":"message"}: 400 validation/JSON, 415 content type, 404
153 | missing records, 409 related-record conflict, 503 database failure. Failed writes
154 | roll back and expose no SQL parameters or connection credentials. HTTP errors
155 | retain their status and headers. React handles non-JSON/network failures too.
156 | 
157 | ## Financial definitions and schema
158 | 
159 | Four tables: categories, platforms, items, sales. Each has an integer primary key;
160 | required foreign keys use RESTRICT. Category/platform names are unique; the
161 | unique sales.item_id enforces at most one sale per item. No cascade deletion
162 | removes history. NUMERIC(10,2) stores money; NUMERIC(5,2) stores 0–100% fees.
163 | 
164 | - Fee = sale price × saved fee percentage / 100, rounded per sale to cents with
165 |   ROUND_HALF_UP. PostgreSQL NUMERIC ROUND agrees with Python Decimal here.
166 | - Net profit = sale price − purchase price − rounded fee − shipping.
167 | - Sale margin = profit / sale price × 100, rounded to two decimals; zero price → 0%.
168 | - Revenue, fees, purchase costs, shipping, and realized profit sum completed
169 |   sales only. Unsold purchases are never treated as realized losses.
170 | - Report margin = total net profit / total revenue × 100; zero revenue → 0%.
171 | - Average sale margin = arithmetic mean of displayed per-sale margins, rounded
172 |   to two decimals. It is different from revenue-weighted report margin.
173 | - Unsold inventory value = sum of purchase prices for items without a sale.
174 | - Sold count counts sales/unique sold items; total/unsold counts count items.
175 | 
176 | ## Tests
177 | 
178 | From the root, with PostgreSQL running:
179 | 
180 | ```sh
181 | backend/.venv/bin/python -m unittest discover -s backend/tests -v
182 | backend/.venv/bin/python -m pip check
183 | cd frontend
184 | npm run build
185 | npm run lint
186 | ```
187 | 
188 | Final verification: 25 backend tests passed; a clean npm ci and the build/lint
189 | checks passed with the locked Vite 8.2.2 dependencies. Tests create
190 | random PostgreSQL schemas inside transactions and roll them back. Route-test
191 | commits release savepoints inside the uncommitted outer transaction. They do
192 | not reset existing inventory. Independent-connection browser tests verify real
193 | commit/persistence beyond those transaction-isolated unit/integration tests.
194 | 
195 | Optional Chrome tests (both application servers must be running):
196 | 
197 | ```sh
198 | npm install --prefix /private/tmp/vendalyt-qa --no-package-lock --no-audit --no-fund playwright
199 | env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/inventory.browser.cjs
200 | env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/workflow.browser.cjs
201 | ```
202 | 
203 | Playwright is test-only tooling outside the app. Tests use installed Google
204 | Chrome, real CRUD/report APIs, and their own uniquely named records; cleanup
205 | deletes those test records. The inventory error scenario deliberately mocks a
206 | 503. The full workflow checks $34 → $70 report changes using a platform with a
207 | 10% example default. Other browsers are not certified by this test.
208 | 
209 | ## Manual operation and troubleshooting
210 | 
211 | Separate-server alternative: run Flask with
212 | `backend/.venv/bin/flask --app backend.app:create_app run --port 5001`, then run
213 | `npm run dev -- --host 127.0.0.1 --port 5173 --strictPort` inside frontend.
214 | 
215 | - Missing dependencies: repeat the venv/pip or frontend npm ci steps as needed.
216 | - PostgreSQL unavailable: inspect .pgdata/server.log, DATABASE_URL, and pg_ctl
217 |   status. In Codex's sandbox a process-status/socket check may need native approval.
218 | - Port in use: stop the old terminal's server with Ctrl+C and retry.
219 | - Vite serves the page but requests fail: Flask must run on port 5001.
220 | - Static dist deployment: configure a reverse proxy for /api; Vite's development
221 |   proxy does not ship inside the build. No external deployment is configured.
222 | - Launcher stops Flask/Vite but deliberately leaves the database running. To stop
223 |   PostgreSQL explicitly: `/opt/homebrew/opt/postgresql@17/bin/pg_ctl -D .pgdata stop`.
```

- Lines 1–8: This section explains Vendalyt. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 9–28: This section explains Run it on this computer. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 29–42: This section explains Separate phase documentation. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 43–73: This section explains First-time setup on another Mac. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 74–89: This section explains Optional demo records. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 90–100: This section explains App workflow. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 101–156: This section explains API contract. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 157–175: This section explains Financial definitions and schema. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 176–208: This section explains Tests. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 209–223: This section explains Manual operation and troubleshooting. Its prose and exact commands are for the reader; they do not execute merely by loading the application.

#### docs/demo-guide.md

Documentation and runnable instructions; read by the user and not imported by the app.

```text
  1 | # Vendalyt — Professor demo (approximately 10 minutes)
  2 | 
  3 | ## Before the demo
  4 | 
  5 | 1. Open a terminal at the project root and run `python3 run.py`.
  6 | 2. Wait for “Vendalyt is ready”, then open http://127.0.0.1:5173.
  7 | 3. If you want prepared examples, run this once in another terminal:
  8 |    `backend/.venv/bin/flask --app backend.app:create_app demo-data`.
  9 | 4. Keep backend/models.py, backend/routes/items.py, backend/routes/sales.py,
 10 |    backend/routes/reports.py, frontend/src/pages/Inventory.jsx, and
 11 |    frontend/src/components/ReportFilters.jsx ready in the editor.
 12 | 5. Use a fresh item name for the live demonstration. Do not rerun seeds between
 13 |    demonstrations unless you deliberately want missing demo items recreated.
 14 | 
 15 | ## 0–2 minutes: explain the data model and dashboard
 16 | 
 17 | Show the four tables in models.py. Explain that primary keys identify records,
 18 | category/platform foreign keys link records, and sales.item_id is unique so one
 19 | item cannot be sold twice. Status comes from sale existence. Foreign keys use
 20 | RESTRICT: deleting an item cannot silently delete its financial history.
 21 | 
 22 | Show the dashboard. Revenue/profit include sales only. Unsold inventory is an
 23 | asset at purchase cost, not a realized loss. Explain that all values come from
 24 | Flask endpoints and PostgreSQL aggregates, not hardcoded React totals.
 25 | 
 26 | ## 2–4 minutes: inventory CRUD and dynamic choices
 27 | 
 28 | Navigate to Inventory & Sales. Add “Professor demo sneakers”: purchase $100,
 29 | purchase date 2026-11-01, category Sneakers, condition Used - good. Reload the
 30 | page to demonstrate persistence. Edit its name/condition and save.
 31 | 
 32 | Point to ItemForm's mapped category options and GET /api/categories in lookups.py.
 33 | The database supplies the choices. Show validate_item and commit in items.py.
 34 | SQLAlchemy binds values rather than concatenating user input into SQL strings.
 35 | 
 36 | ## 4–6 minutes: sale and financial calculations
 37 | 
 38 | Click Sell for the item. Choose a platform whose displayed illustrative default
 39 | is 10.00%; enter sale price $160, shipping $10, date 2026-11-02. Save.
 40 | 
 41 | Explain: fee = $16; net = $160 − $100 − $16 − $10 = $34; margin = 21.25%.
 42 | Show the saved fee in sales.py and the Decimal calculation in finance.py.
 43 | Changing the platform default later does not rewrite this saved percentage.
 44 | 
 45 | ## 6–9 minutes: required before/after report demonstration
 46 | 
 47 | 1. Open Analytics and show the item's $34 profit row.
 48 | 2. Filter by its platform, category, and start/end date 2026-11-02; Apply.
 49 | 3. Point to the SQLAlchemy WHERE filters and SUM expressions in reports.py.
 50 | 4. Return to Inventory & Sales, edit its sale price to $200, and Save sale.
 51 | 5. Return to Analytics and apply the same filters again.
 52 | 6. Show $70 profit: $200 − $100 − $20 − $10. Margin is now 35.00%.
 53 | 7. Explain that a new PostgreSQL query produced the updated report.
 54 | 8. Reset filters to show all sales. Dashboard refresh/navigation also shows
 55 |    updated aggregates. A future date filter demonstrates the empty state.
 56 | 
 57 | Report totals may include other matching sales; the demonstrated row must show
 58 | $34 before and $70 afterward. Sample platform percentages are course examples,
 59 | not claims about a marketplace's current commercial fee policy.
 60 | 
 61 | ## 9–10 minutes: deletion and rubric recap
 62 | 
 63 | Delete the demonstrated sale with confirmation. The item becomes Unsold and
 64 | its sale disappears from Analytics. Delete that now-unsold item with confirmation.
 65 | All changes persist without manual SQL edits.
 66 | 
 67 | Review: normalized tables/constraints; inventory and sales insert/update/delete;
 68 | combined SQL reporting filters and live before/after query results; categories
 69 | and platforms populated dynamically. Stop the application with Ctrl+C when done.
 70 | 
 71 | ## Interview questions to practice
 72 | 
 73 | - Why PostgreSQL NUMERIC and Python Decimal? Exact decimal amounts avoid binary
 74 |   floating-point financial errors; fees round once per sale before totals sum.
 75 | - Why snapshot fees? Historical sales must not change when a lookup default does.
 76 | - Why derive status? A stored sold flag could disagree with the sales table.
 77 | - Why both API validation and database constraints? Helpful errors at the API;
 78 |   constraints protect integrity even if the API is bypassed or requests race.
 79 | - Why RESTRICT instead of cascade? Financial history should require explicit
 80 |   deletion rather than disappearing as a side effect of deleting inventory.
 81 | - What does commit do? Flush pending ORM writes and make the PostgreSQL
 82 |   transaction durable. A failed write needs rollback before session reuse.
 83 | - Why refresh after mutations? The server/database remain authoritative; later
 84 |   reports always query stored rows instead of reusing frontend sample totals.
 85 | - Why is average margin different from overall margin? Average gives every sale
 86 |   equal weight; overall divides all profit by all revenue.
 87 | - What changes if purchase cost/category is edited? Reports use current item
 88 |   fields; only fee percentage is explicitly snapshotted by this schema.
 89 | - What is still future Stage 3 work? Index/performance analysis and explicit
 90 |   concurrency/isolation demonstrations. Normal validation and parameter binding
 91 |   are already present without adding those advanced demonstrations now.
```

- Lines 1–2: This section explains Vendalyt — Professor demo (approximately 10 minutes). Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 3–14: This section explains Before the demo. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 15–25: This section explains 0–2 minutes: explain the data model and dashboard. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 26–35: This section explains 2–4 minutes: inventory CRUD and dynamic choices. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 36–44: This section explains 4–6 minutes: sale and financial calculations. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 45–60: This section explains 6–9 minutes: required before/after report demonstration. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 61–70: This section explains 9–10 minutes: deletion and rubric recap. Its prose and exact commands are for the reader; they do not execute merely by loading the application.
- Lines 71–91: This section explains Interview questions to practice. Its prose and exact commands are for the reader; they do not execute merely by loading the application.

### 4. Architecture and integration walkthrough

python3 run.py → re-exec existing venv → configure app → ensure known local PostgreSQL cluster runs → schema connectivity check → free-port checks → start Flask/Vite → poll both real HTTP endpoints → print ready URL → supervise → Ctrl+C terminates only owned web processes. Data is never reset. Explicit demo-data → base seed → INSERT missing demo items/sales → COMMIT.

### 5. Database explanation

No schema changes. Demo data uses existing categories/platforms and preserves existing demo rows and historical snapshots on reruns. Demo inserts are committed as one batch after the existing base seed. Tests use rollback-only temporary schemas; real-browser tests use actual committed rows and clean up their own records. Financial rules remain those verified in Phases 3/4.

### 6. Tests executed

Final: 25 backend tests passed; clean npm ci restored locked Vite 8.2.2 dependencies; production build and lint passed without warnings; Python compilation and pip dependency checks passed. Both Chrome scripts passed against the completed app. The full workflow also passed with prepared demo sales present. Launcher readiness, occupied-port rejection, and clean shutdown were tested. See the final verification notes below.

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -v
cd frontend
npm run build
npm run lint
```

Browser commands (workspace root, both servers running):

```sh
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/inventory.browser.cjs
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/workflow.browser.cjs
```

The inventory script verifies dynamic options, browser CRUD, reload persistence,
independent PostgreSQL reads, cancel/confirm deletion, 390px overflow, error/retry,
and no page errors. The workflow script verifies dynamic platforms, sale CRUD,
dashboard API/UI agreement, combined filters/reset, $34→$70 report changes,
reload persistence, sale deletion restoring unsold/report state, empty results,
mobile layouts, and no page errors. Only the deliberate inventory 503 is mocked.

A first workflow run matched old Inventory rows during navigation; the test now
waits for the new page heading. No production behavior was changed for that test
race. The prepared demo loader was tested for repeatability and preservation of
edits/deleted sales. Existing user data was not reset.

### 7. Integration verification

React ↔ Fetch ↔ Vite ↔ Flask ↔ SQLAlchemy ↔ PostgreSQL verified through actual Chrome mutations, fresh page loads, report filtering, and independent database connections. Original foundation and inventory regression tests still pass.

### 8. Issues and limitations

The launcher requires the already-installed prerequisites and existing database/schema; it does not install/reset them. It manages only the known project cluster and leaves PostgreSQL running on exit. Production static hosting needs an API reverse proxy. Tests exercised installed Chrome, not every browser. Phase 3/4 docs are historical snapshots. No Stage 3 performance/isolation demonstrations or external deployment were added.

### 9. How to run and test this phase myself

The final application runs with `python3 run.py` from the root; open
http://127.0.0.1:5173 and stop with Ctrl+C. For manual separate servers, run
Flask on 5001 and Vite on 5173 as documented in README.md. Do not run the
historical source copies as independent installations.

### 10. CS 348 rubric coverage

All requested Stage 2 behaviors are implemented and exercised: schema/constraints (10), inventory and sales mutations (25), filtered database reports changing after writes (25), dynamic UI lookups (5). This is an implementation-readiness assessment, not a guarantee of a particular grade.

### 11. Readiness for the next phase

Phase 5 is complete. See docs/demo-guide.md for the final demonstration and README.md for startup.
