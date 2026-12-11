## PHASE 3 COMPLETE — Sales Management and Profitability

### 1. What was implemented

Added sales CRUD, dynamic platforms, controlled record/edit sale forms, completed-sales table, fee snapshots, exact financial calculations, duplicate prevention, and date/history protections. No report/dashboard endpoints are present in this historical snapshot.

### 2. Files created or modified

- `backend/finance.py` — Shared exact financial calculations. sales.py imports money and sale_financials; reports.py reuses money and HUNDRED. No Flask request or database mutation occurs here.
- `backend/validation.py` — Small validation helpers used by the sales and reporting routes. abort raises an HTTP exception handled as JSON in app.py. These helpers never commit.
- `backend/routes/sales.py` — Sales blueprint registered by app.py. Uses Item/Platform/Sale from models.py, validation helpers, and finance helpers. Inventory fetches it; reports reuse its serializer. All writes commit through models.db.
- `backend/app.py` — Application factory used by Flask CLI, tests, and run.py. Registers inventory/lookup/sales (and later report) blueprints; shared error handling and explicit setup commands prevent startup data resets.
- `backend/routes/lookups.py` — Read-only blueprint imported by app.py and fetched by Inventory/Analytics. Lookup choices are PostgreSQL records, not hardcoded React arrays.
- `backend/routes/items.py` — Existing inventory blueprint. Phase 3 adds purchase-date validation against an existing sale; all Phase 2 CRUD remains intact. Imported by app.py, fetched by Inventory.jsx.
- `backend/tests/test_sales.py` — Sales integration suite using the Phase 2 transaction-isolated PostgreSQL fixture. Imports test_items as a module so its test class is not accidentally rediscovered here.
- `frontend/src/components/SaleForm.jsx` — Reusable controlled sale form rendered by Inventory. Props provide current sale/item selection, fetched items/platforms, pending state, and parent save/cancel callbacks. It never fetches directly.
- `frontend/src/components/SalesTable.jsx` — Presentational completed-sales table. Inventory passes fetched sales and mutation callbacks; the shared currency helper formats display only.
- `frontend/src/pages/Inventory.jsx` — Controller for inventory and sales. App mounts this page; it fetches through api.js and passes data/callbacks to ItemForm, ItemTable, SaleForm, and SalesTable.
- `frontend/src/components/ItemTable.jsx` — Existing inventory display component; Phase 3 adds a Sell action for unsold rows. Receives current records and callbacks from Inventory; no API state lives here.
- `frontend/src/index.css` — Documentation and user instructions.
- `docs/phase-3-walkthrough.md` — this numbered source/report document.
- `docs/phase-3/source/` — immutable teaching copies of the source at this phase boundary; not imported or executed by the live app.

### 3. Complete line-by-line code walkthrough

The full contents are shown below. Line references apply to each listing, not to
this Markdown document. Blank lines separate sections; closing braces/tags finish
the enclosing structure. Each explanation covers the exact identified lines.

#### backend/finance.py

Shared exact financial calculations. sales.py imports money and sale_financials; reports.py reuses money and HUNDRED. No Flask request or database mutation occurs here.

```text
  1 | from decimal import Decimal, ROUND_HALF_UP
  2 | 
  3 | 
  4 | CENT = Decimal("0.01")
  5 | HUNDRED = Decimal("100")
  6 | 
  7 | 
  8 | def money(value):
  9 |     return format(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP), ".2f")
 10 | 
 11 | 
 12 | def sale_financials(sale):
 13 |     fee = (sale.sale_price * sale.fee_percentage / HUNDRED).quantize(CENT, rounding=ROUND_HALF_UP)
 14 |     profit = sale.sale_price - sale.item.purchase_price - fee - sale.shipping_cost
 15 |     margin = profit / sale.sale_price * HUNDRED if sale.sale_price else Decimal("0")
 16 |     return {"platform_fee": money(fee), "net_profit": money(profit), "profit_margin": money(margin)}
```

- Lines 1–3: Import Decimal for exact arithmetic and ROUND_HALF_UP for the documented cent/percentage rule.
- Lines 4–7: Define exact decimal cent and percentage-denominator constants; using strings avoids introducing binary floating-point values.
- Lines 8–11: money(value) converts a numeric value to Decimal, quantizes to two places with half-up rounding, then returns a fixed two-decimal string. It also formats percentages consistently.
- Lines 12–16: Accept a Sale ORM object. Compute the marketplace fee and round it once to cents. Subtract purchase price, rounded fee, and shipping to obtain realized profit. Compute percentage only for nonzero sale price; use zero otherwise. Return serialized fee, profit, and margin. Accessing sale.item traverses its foreign-key relationship; the caller eager-loads it for list queries.

#### backend/validation.py

Small validation helpers used by the sales and reporting routes. abort raises an HTTP exception handled as JSON in app.py. These helpers never commit.

```text
  1 | import re
  2 | from datetime import date
  3 | from decimal import Decimal, InvalidOperation
  4 | 
  5 | from flask import abort
  6 | 
  7 | 
  8 | def decimal_value(value, field, maximum=Decimal("99999999.99")):
  9 |     try:
 10 |         if isinstance(value, bool) or not isinstance(value, (str, int, float)):
 11 |             raise ValueError
 12 |         result = Decimal(str(value))
 13 |         if not result.is_finite() or not 0 <= result <= maximum or result.as_tuple().exponent < -2:
 14 |             raise ValueError
 15 |         return result.quantize(Decimal("0.01"))
 16 |     except (InvalidOperation, ValueError):
 17 |         abort(400, description=f"{field} must be between 0 and {maximum} with at most two decimal places.")
 18 | 
 19 | 
 20 | def date_value(value, field):
 21 |     if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
 22 |         abort(400, description=f"{field} must use YYYY-MM-DD.")
 23 |     try:
 24 |         return date.fromisoformat(value)
 25 |     except ValueError:
 26 |         abort(400, description=f"{field} must be a valid calendar date.")
 27 | 
 28 | 
 29 | def record_id(value, field):
 30 |     if type(value) is not int or not 1 <= value <= 2147483647:
 31 |         abort(400, description=f"{field} must be a positive integer.")
 32 |     return value
```

- Lines 1–7: Import regex/date parsing and exact decimal/error types; import Flask abort for safe client validation failures.
- Lines 8–11: Accept an input, field label, and NUMERIC(10,2) default maximum. Start guarded conversion; reject booleans and non-string/non-number containers.
- Lines 12–15: Parse the textual representation with Decimal. Reject nonfinite values, negative/oversized amounts, or more than two fractional places. Normalize valid values to cents and return them.
- Lines 16–19: Convert invalid syntax/range/precision to a field-specific HTTP 400 message instead of a database exception.
- Lines 20–22: Require an exact ASCII YYYY-MM-DD string and reject other types/formats before parsing.
- Lines 23–28: Return a real calendar date; impossible dates raise ValueError and become a helpful HTTP 400.
- Lines 29–32: Require a positive signed-32-bit integer, excluding booleans through exact type comparison. Return the validated primary/foreign-key value.

#### backend/routes/sales.py

Sales blueprint registered by app.py. Uses Item/Platform/Sale from models.py, validation helpers, and finance helpers. Inventory fetches it; reports reuse its serializer. All writes commit through models.db.

```text
  1 | from flask import Blueprint, abort, jsonify, request
  2 | from sqlalchemy.orm import joinedload
  3 | 
  4 | from backend.finance import money, sale_financials
  5 | from backend.models import Item, Platform, Sale, db
  6 | from backend.validation import date_value, decimal_value, record_id
  7 | 
  8 | 
  9 | sales = Blueprint("sales", __name__, url_prefix="/api/sales")
 10 | FIELDS = {"item_id", "platform_id", "sale_price", "shipping_cost", "sale_date"}
 11 | 
 12 | 
 13 | def serialize_sale(sale):
 14 |     return {
 15 |         "id": sale.id, "item_id": sale.item_id, "item_name": sale.item.name,
 16 |         "category_id": sale.item.category_id, "category_name": sale.item.category.name,
 17 |         "platform_id": sale.platform_id, "platform_name": sale.platform.name,
 18 |         "purchase_price": money(sale.item.purchase_price), "sale_price": money(sale.sale_price),
 19 |         "fee_percentage": money(sale.fee_percentage), "shipping_cost": money(sale.shipping_cost),
 20 |         "sale_date": sale.sale_date.isoformat(), **sale_financials(sale),
 21 |     }
 22 | 
 23 | 
 24 | def validate_sale(data, existing=None):
 25 |     if not isinstance(data, dict) or set(data) != FIELDS:
 26 |         abort(400, description="Provide exactly item_id, platform_id, sale_price, shipping_cost, and sale_date.")
 27 |     item_id = record_id(data["item_id"], "item_id")
 28 |     platform_id = record_id(data["platform_id"], "platform_id")
 29 |     item = db.session.get(Item, item_id)
 30 |     platform = db.session.get(Platform, platform_id)
 31 |     if item is None or platform is None:
 32 |         abort(400, description="Choose an existing item and platform.")
 33 |     if existing and item_id != existing.item_id:
 34 |         abort(400, description="A sale's item cannot be changed. Delete the sale to record a different item.")
 35 |     if not existing and item.sale is not None:
 36 |         abort(409, description="This item already has a sale.")
 37 |     sold_on = date_value(data["sale_date"], "sale_date")
 38 |     if sold_on < item.purchase_date:
 39 |         abort(400, description="sale_date cannot be before the item's purchase date.")
 40 |     fee = existing.fee_percentage if existing and platform_id == existing.platform_id else platform.fee_percentage
 41 |     return dict(item_id=item_id, platform_id=platform_id, fee_percentage=fee,
 42 |                 sale_price=decimal_value(data["sale_price"], "sale_price"),
 43 |                 shipping_cost=decimal_value(data["shipping_cost"], "shipping_cost"), sale_date=sold_on)
 44 | 
 45 | 
 46 | def find_sale(sale_id):
 47 |     sale = db.session.get(Sale, sale_id)
 48 |     if sale is None:
 49 |         abort(404, description="Sale not found.")
 50 |     return sale
 51 | 
 52 | 
 53 | @sales.get("")
 54 | def list_sales():
 55 |     query = db.select(Sale).options(joinedload(Sale.item).joinedload(Item.category), joinedload(Sale.platform)).order_by(Sale.sale_date.desc(), Sale.id.desc())
 56 |     return jsonify([serialize_sale(sale) for sale in db.session.scalars(query).all()])
 57 | 
 58 | 
 59 | @sales.post("")
 60 | def create_sale():
 61 |     sale = Sale(**validate_sale(request.get_json()))
 62 |     db.session.add(sale)
 63 |     db.session.commit()
 64 |     return jsonify(serialize_sale(sale)), 201
 65 | 
 66 | 
 67 | @sales.put("/<int:sale_id>")
 68 | def update_sale(sale_id):
 69 |     sale = find_sale(sale_id)
 70 |     values = validate_sale(request.get_json(), sale)
 71 |     for field, value in values.items():
 72 |         setattr(sale, field, value)
 73 |     db.session.commit()
 74 |     return jsonify(serialize_sale(sale))
 75 | 
 76 | 
 77 | @sales.delete("/<int:sale_id>")
 78 | def delete_sale(sale_id):
 79 |     db.session.delete(find_sale(sale_id))
 80 |     db.session.commit()
 81 |     return "", 204
```

- Lines 1–8: Import route/request/error/JSON helpers, eager loading, financial formatting/calculation, ORM models/session, and field validators.
- Lines 9–12: Create /api/sales blueprint and define the exact five editable request fields. Client-supplied fee_percentage is deliberately absent.
- Lines 13–23: Build a JSON-ready sale representation: primary/foreign keys, related names/category, exact purchase/sale/shipping amounts, stored fee snapshot, ISO date, and calculated financials. Related objects come from ORM relationships, not duplicate stored name columns.
- Lines 24–28: Accept decoded JSON and an optional existing sale. Require exactly the supported field set, then validate integer item/platform IDs.
- Lines 29–32: Look up the item and platform by primary key. Return HTTP 400 if either lookup is missing. These checks provide useful messages; database foreign keys remain the final integrity boundary.
- Lines 33–36: Reject reassignment of an existing sale to a different item. For new sales, reject an item that already has a sale with HTTP 409. The unique sales.item_id also protects racing requests.
- Lines 37–40: Parse sale_date, reject a sale before purchase, and choose the fee snapshot: preserve the old fee on the same platform or copy the newly selected platform default.
- Lines 41–45: Return only validated/normalized fields, parsing price and shipping as exact nonnegative cent amounts. No write has happened during validation.
- Lines 46–52: Load a sale by primary key; return HTTP 404 when absent or the ORM object when found.
- Lines 53–58: Register GET /api/sales. Query Sale ordered by descending date/ID and eager-load item/category and platform. Serialize each row into a JSON array without per-row lookup queries.
- Lines 59–66: Register POST. Parse/validate JSON, construct Sale including the copied fee snapshot, add and commit its INSERT, then return HTTP 201 with financials. App-level database handlers roll back failures.
- Lines 67–76: Register PUT. Find the existing sale, validate the full body before assigning attributes, commit UPDATE, and return current financials with HTTP 200.
- Lines 77–81: Register DELETE. Find the sale or return 404, schedule its deletion and commit, then return empty HTTP 204. The item remains and becomes unsold because status is derived.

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
 28 |     app.register_blueprint(sales)
 29 |     app.register_blueprint(items)
 30 |     app.register_blueprint(lookups)
 31 | 
 32 |     @app.errorhandler(HTTPException)
 33 |     def http_error(error):
 34 |         response = error.get_response()
 35 |         response.data = app.json.dumps({"error": error.description})
 36 |         response.content_type = "application/json"
 37 |         return response
 38 | 
 39 |     @app.errorhandler(IntegrityError)
 40 |     def integrity_error(error):
 41 |         db.session.rollback()
 42 |         return jsonify(error="The change conflicts with related records. Refresh and try again."), 409
 43 | 
 44 |     @app.errorhandler(SQLAlchemyError)
 45 |     def database_error(error):
 46 |         db.session.rollback()
 47 |         return jsonify(error="The database is unavailable. Please try again."), 503
 48 | 
 49 |     @app.get("/api/health")
 50 |     def health():
 51 |         try:
 52 |             db.session.execute(text("SELECT 1"))
 53 |             return jsonify(status="ok", database="connected")
 54 |         except SQLAlchemyError:
 55 |             db.session.rollback()
 56 |             return jsonify(status="unavailable", database="unavailable"), 503
 57 | 
 58 |     @app.cli.command("init-db")
 59 |     def init_db():
 60 |         """Create missing tables without deleting existing records."""
 61 |         try:
 62 |             db.create_all()
 63 |         except SQLAlchemyError:
 64 |             raise click.ClickException("Database initialization failed; check your local configuration.") from None
 65 |         click.echo("Database tables initialized; existing records preserved.")
 66 | 
 67 |     @app.cli.command("seed")
 68 |     def seed_command():
 69 |         """Insert missing sample records in one transaction."""
 70 |         from backend.seed import seed_data
 71 |         try:
 72 |             seed_data()
 73 |         except SQLAlchemyError:
 74 |             db.session.rollback()
 75 |             raise click.ClickException("Seeding failed; no seed changes were committed.") from None
 76 |         click.echo("Sample data ready. Platform fees are illustrative only.")
 77 | 
 78 |     return app
```

- Lines 1–14: Import environment/path tools, Click, dotenv, Flask/JSON, safe SQL text/URL parsing, SQLAlchemy exception types, HTTP exceptions, and the shared models.db extension.
- Lines 15–19: Define the factory with optional test overrides. Load backend/.env without replacing shell values, create Flask, configure the database URI and disabled modification signals, and apply explicit overrides.
- Lines 20–24: Check the effective URI uses PostgreSQL/psycopg, set pool health checks/five-second connection timeout, and initialize the shared db extension.
- Lines 25–31: Import each blueprint and register it on this concrete application. Imports use the real project modules; no placeholder route is installed. The Phase 3 snapshot has sales/items/lookups, Phase 4 adds reports, and Phase 5 adds a CLI below.
- Lines 32–38: Preserve HTTP status and headers from the original HTTP error, replace the body with an error JSON object, set JSON content type, and return it.
- Lines 39–43: Roll back a constraint-conflicting database write and return safe HTTP 409 JSON without driver SQL/parameters.
- Lines 44–48: Roll back other database failures and return generic HTTP 503 JSON; the more specific integrity handler takes precedence.
- Lines 49–57: Health route executes SELECT 1 through PostgreSQL, returns connected JSON on success, and rolls back/returns generic 503 unavailable JSON on database failure.
- Lines 58–66: Explicit initialization CLI: create missing tables from metadata, preserve existing records, convert database failures to a safe Click error, and print success only on completion.
- Lines 67–77: Explicit sample seed CLI: lazily import seed_data, run it, roll back database failures with a safe message, and print the illustrative-fee reminder. It is never called automatically on ordinary startup.
- Lines 78–78: Return the fully configured app; ordinary startup does not call any seed/demo CLI.

#### backend/routes/lookups.py

Read-only blueprint imported by app.py and fetched by Inventory/Analytics. Lookup choices are PostgreSQL records, not hardcoded React arrays.

```text
  1 | from flask import Blueprint, jsonify
  2 | 
  3 | from backend.models import Category, Platform, db
  4 | 
  5 | 
  6 | lookups = Blueprint("lookups", __name__, url_prefix="/api")
  7 | 
  8 | 
  9 | @lookups.get("/categories")
 10 | def list_categories():
 11 |     categories = db.session.scalars(db.select(Category).order_by(Category.name)).all()
 12 |     return jsonify([{"id": category.id, "name": category.name} for category in categories])
 13 | 
 14 | 
 15 | @lookups.get("/platforms")
 16 | def list_platforms():
 17 |     platforms = db.session.scalars(db.select(Platform).order_by(Platform.name)).all()
 18 |     return jsonify([{"id": platform.id, "name": platform.name, "fee_percentage": format(platform.fee_percentage, ".2f")} for platform in platforms])
```

- Lines 1–8: Import Blueprint/jsonify and Category/Platform/db; create the /api lookup blueprint.
- Lines 9–14: SELECT categories ordered by name and return numeric IDs and names as a JSON array.
- Lines 15–18: SELECT platforms ordered by name and return IDs, names, and two-decimal default fee percentages. Reads do not commit or modify historical sale snapshots.

#### backend/routes/items.py

Existing inventory blueprint. Phase 3 adds purchase-date validation against an existing sale; all Phase 2 CRUD remains intact. Imported by app.py, fetched by Inventory.jsx.

```text
  1 | import re
  2 | from datetime import date
  3 | from decimal import Decimal, InvalidOperation
  4 | 
  5 | from flask import Blueprint, abort, jsonify, request
  6 | from sqlalchemy.orm import joinedload
  7 | 
  8 | from backend.models import Category, Item, db
  9 | 
 10 | 
 11 | items = Blueprint("items", __name__, url_prefix="/api/items")
 12 | FIELDS = {"name", "category_id", "purchase_price", "purchase_date", "condition"}
 13 | 
 14 | 
 15 | def validate_item(data):
 16 |     if not isinstance(data, dict) or set(data) != FIELDS:
 17 |         abort(400, description="Provide exactly name, category_id, purchase_price, purchase_date, and condition.")
 18 |     values = {}
 19 |     for field, limit in (("name", 160), ("condition", 80)):
 20 |         value = data[field]
 21 |         if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
 22 |             abort(400, description=f"{field} must be nonblank text of at most {limit} characters.")
 23 |         values[field] = value.strip()
 24 |     category_id = data["category_id"]
 25 |     if type(category_id) is not int or not 1 <= category_id <= 2147483647:
 26 |         abort(400, description="category_id must be a positive integer.")
 27 |     if db.session.get(Category, category_id) is None:
 28 |         abort(400, description="Choose an existing category.")
 29 |     values["category_id"] = category_id
 30 |     try:
 31 |         raw_price = data["purchase_price"]
 32 |         if isinstance(raw_price, bool) or not isinstance(raw_price, (str, int, float)):
 33 |             raise ValueError
 34 |         price = Decimal(str(raw_price))
 35 |         if not price.is_finite() or not 0 <= price <= Decimal("99999999.99") or price.as_tuple().exponent < -2:
 36 |             raise ValueError
 37 |         values["purchase_price"] = price.quantize(Decimal("0.01"))
 38 |     except (InvalidOperation, ValueError):
 39 |         abort(400, description="purchase_price must be between 0 and 99999999.99 with at most two decimal places.")
 40 |     raw_date = data["purchase_date"]
 41 |     if not isinstance(raw_date, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_date):
 42 |         abort(400, description="purchase_date must use YYYY-MM-DD.")
 43 |     try:
 44 |         values["purchase_date"] = date.fromisoformat(raw_date)
 45 |     except ValueError:
 46 |         abort(400, description="purchase_date must be a valid calendar date.")
 47 |     return values
 48 | 
 49 | 
 50 | def serialize_item(item):
 51 |     return {
 52 |         "id": item.id,
 53 |         "name": item.name,
 54 |         "category_id": item.category_id,
 55 |         "category_name": item.category.name,
 56 |         "purchase_price": format(item.purchase_price, ".2f"),
 57 |         "purchase_date": item.purchase_date.isoformat(),
 58 |         "condition": item.condition,
 59 |         "status": "sold" if item.sale is not None else "unsold",
 60 |     }
 61 | 
 62 | 
 63 | def find_item(item_id):
 64 |     item = db.session.get(Item, item_id)
 65 |     if item is None:
 66 |         abort(404, description="Inventory item not found.")
 67 |     return item
 68 | 
 69 | 
 70 | @items.get("")
 71 | def list_items():
 72 |     query = db.select(Item).options(joinedload(Item.category), joinedload(Item.sale)).order_by(Item.id.desc())
 73 |     return jsonify([serialize_item(item) for item in db.session.scalars(query).all()])
 74 | 
 75 | 
 76 | @items.post("")
 77 | def create_item():
 78 |     item = Item(**validate_item(request.get_json()))
 79 |     db.session.add(item)
 80 |     db.session.commit()
 81 |     return jsonify(serialize_item(item)), 201
 82 | 
 83 | 
 84 | @items.put("/<int:item_id>")
 85 | def update_item(item_id):
 86 |     item = find_item(item_id)
 87 |     values = validate_item(request.get_json())
 88 |     if item.sale is not None and values["purchase_date"] > item.sale.sale_date:
 89 |         abort(400, description="purchase_date cannot be after the existing sale date.")
 90 |     for field, value in values.items():
 91 |         setattr(item, field, value)
 92 |     db.session.commit()
 93 |     return jsonify(serialize_item(item))
 94 | 
 95 | 
 96 | @items.delete("/<int:item_id>")
 97 | def delete_item(item_id):
 98 |     item = find_item(item_id)
 99 |     if item.sale is not None:
100 |         abort(409, description="This item has a sale. Delete its sale before deleting the item.")
101 |     db.session.delete(item)
102 |     db.session.commit()
103 |     return "", 204
```

- Lines 1–10: Import regex/date/Decimal validation, Flask route/request/error/JSON helpers, eager loading, and Category/Item/shared db.
- Lines 11–14: Create the /api/items blueprint and define the exact allowed editable fields.
- Lines 15–17: Require a JSON object containing exactly all five editable fields, otherwise return a safe 400.
- Lines 18–23: Prepare validated values. Check name/condition types, trimmed nonblank content, and 160/80 character limits, then retain trimmed strings.
- Lines 24–29: Require a positive 32-bit JSON integer, rejecting booleans, verify the category exists by primary-key lookup, and retain its foreign-key ID.
- Lines 30–37: Parse string/number prices to Decimal, rejecting booleans/containers, nonfinite/negative/oversized values, and excess precision. Quantize accepted values to cents.
- Lines 38–39: Translate decimal errors into a clear HTTP 400 response.
- Lines 40–49: Require strict ISO date format, parse a real calendar date, reject impossible dates, and return validated values.
- Lines 50–62: Return item ID/name, category ID/name, fixed two-decimal purchase price, ISO purchase date, condition, and sold/unsold derived from the sale relationship.
- Lines 63–69: Load an item by primary key, returning HTTP 404 if absent.
- Lines 70–75: SELECT items in descending ID order and eager-load category/sale before serialization; return a JSON array.
- Lines 76–83: Parse/validate all fields, construct Item, add and commit INSERT, then return its representation with HTTP 201.
- Lines 84–95: Find and fully validate the item before modification. Reject moving its purchase date after an existing sale. Assign allowed fields, commit UPDATE, and return serialized current state.
- Lines 96–103: Reject deleting a sold item with 409, otherwise commit DELETE and return empty 204. PostgreSQL RESTRICT backs up the application check.

#### backend/tests/test_sales.py

Sales integration suite using the Phase 2 transaction-isolated PostgreSQL fixture. Imports test_items as a module so its test class is not accidentally rediscovered here.

```text
  1 | import unittest
  2 | from decimal import Decimal
  3 | 
  4 | import test_items
  5 | from backend.models import Platform, Sale, db
  6 | 
  7 | 
  8 | class SalesTests(unittest.TestCase):
  9 |     setUp = test_items.InventoryTests.setUp
 10 |     tearDown = test_items.InventoryTests.tearDown
 11 | 
 12 |     def prepare(self):
 13 |         item = self.client.post("/api/items", json=self.payload | {"purchase_price": "100.00"}).json
 14 |         platform = Platform(name="Sales platform", fee_percentage=Decimal("10"))
 15 |         db.session.add(platform)
 16 |         db.session.commit()
 17 |         return dict(item_id=item["id"], platform_id=platform.id, sale_price="160.00", shipping_cost="10.00", sale_date="2026-11-02")
 18 | 
 19 |     def test_crud_finances_and_status(self):
 20 |         body = self.prepare()
 21 |         response = self.client.post("/api/sales", json=body)
 22 |         self.assertEqual(response.status_code, 201)
 23 |         sale = response.json
 24 |         self.assertEqual((sale["platform_fee"], sale["net_profit"], sale["profit_margin"]), ("16.00", "34.00", "21.25"))
 25 |         self.assertEqual(self.client.get("/api/items").json[0]["status"], "sold")
 26 |         self.assertEqual(self.client.get("/api/sales").json[0]["item_id"], body["item_id"])
 27 |         response = self.client.put(f'/api/sales/{sale["id"]}', json=body | {"sale_price": "200.00"})
 28 |         self.assertEqual(response.status_code, 200)
 29 |         self.assertEqual(response.json["net_profit"], "70.00")
 30 |         db.session.remove()
 31 |         self.assertEqual(db.session.get(Sale, sale["id"]).sale_price, Decimal("200"))
 32 |         self.assertEqual(self.client.delete(f'/api/sales/{sale["id"]}').status_code, 204)
 33 |         self.assertEqual(self.client.get("/api/sales").json, [])
 34 |         self.assertEqual(self.client.get("/api/items").json[0]["status"], "unsold")
 35 | 
 36 |     def test_duplicate_and_missing(self):
 37 |         body = self.prepare()
 38 |         self.assertEqual(self.client.post("/api/sales", json=body).status_code, 201)
 39 |         self.assertEqual(self.client.post("/api/sales", json=body).status_code, 409)
 40 |         self.assertEqual(self.client.put("/api/sales/2147483647", json=body).status_code, 404)
 41 |         self.assertEqual(self.client.delete("/api/sales/2147483647").status_code, 404)
 42 | 
 43 |     def test_invalid_sales(self):
 44 |         body = self.prepare()
 45 |         bad = [{}, body | {"fee_percentage": "10"}]
 46 |         for field, value in (("item_id", True), ("platform_id", "1"), ("item_id", 2147483647), ("platform_id", 2147483647), ("sale_price", "-1"), ("sale_price", "NaN"), ("sale_price", "1.001"), ("shipping_cost", "-1"), ("sale_date", "2026-02-30"), ("sale_date", "2026-10-31")):
 47 |             bad.append(body | {field: value})
 48 |         for value in bad:
 49 |             with self.subTest(value=value):
 50 |                 self.assertEqual(self.client.post("/api/sales", json=value).status_code, 400)
 51 |         self.assertEqual(self.client.get("/api/sales").json, [])
 52 | 
 53 |     def test_snapshot_and_platform_change(self):
 54 |         body = self.prepare()
 55 |         sale = self.client.post("/api/sales", json=body).json
 56 |         platform = db.session.get(Platform, body["platform_id"])
 57 |         platform.fee_percentage = Decimal("30")
 58 |         other = Platform(name="Other sales platform", fee_percentage=Decimal("5"))
 59 |         db.session.add(other)
 60 |         db.session.commit()
 61 |         updated = self.client.put(f'/api/sales/{sale["id"]}', json=body).json
 62 |         self.assertEqual(updated["fee_percentage"], "10.00")
 63 |         updated = self.client.put(f'/api/sales/{sale["id"]}', json=body | {"platform_id": other.id}).json
 64 |         self.assertEqual(updated["fee_percentage"], "5.00")
 65 |         self.assertEqual(updated["platform_fee"], "8.00")
 66 |         lookups = self.client.get("/api/platforms").json
 67 |         self.assertEqual(next(row for row in lookups if row["id"] == platform.id)["fee_percentage"], "30.00")
 68 | 
 69 |     def test_zero_loss_and_rounding(self):
 70 |         body = self.prepare()
 71 |         sale = self.client.post("/api/sales", json=body | {"sale_price": "0", "shipping_cost": "0"}).json
 72 |         self.assertEqual((sale["net_profit"], sale["profit_margin"]), ("-100.00", "0.00"))
 73 |         response = self.client.put(f'/api/sales/{sale["id"]}', json=body | {"sale_price": "0.05", "shipping_cost": "0"})
 74 |         self.assertEqual(response.json["platform_fee"], "0.01")
 75 |         platform = db.session.get(Platform, body["platform_id"])
 76 |         platform.fee_percentage = Decimal("0")
 77 |         db.session.commit()
 78 |         self.client.delete(f'/api/sales/{sale["id"]}')
 79 |         sale = self.client.post("/api/sales", json=body | {"shipping_cost": "0"}).json
 80 |         self.assertEqual((sale["platform_fee"], sale["net_profit"]), ("0.00", "60.00"))
 81 | 
 82 |     def test_item_identity_and_purchase_date(self):
 83 |         body = self.prepare()
 84 |         sale = self.client.post("/api/sales", json=body).json
 85 |         other = self.client.post("/api/items", json=self.payload).json
 86 |         self.assertEqual(self.client.put(f'/api/sales/{sale["id"]}', json=body | {"item_id": other["id"]}).status_code, 400)
 87 |         self.assertEqual(self.client.put(f'/api/items/{body["item_id"]}', json=self.payload | {"purchase_date": "2026-11-03"}).status_code, 400)
```

- Lines 1–7: Import unittest, exact Decimal, the existing fixture module, and models/session.
- Lines 8–11: Reuse setUp/tearDown for isolated schemas, connection-bound sessions, savepoints, and rollback cleanup.
- Lines 12–18: Create a $100 item through its real API, add a platform with 10% default, and return a complete valid $160/$10 shipping sale request.
- Lines 19–35: POST and require fee $16, profit $34, margin 21.25%; check sold status and listing identity. PUT to $200, require profit $70, reload the stored row after session removal, DELETE, and verify empty sales/unsold item.
- Lines 36–42: Create one sale, require HTTP 409 for a second sale on that item, and verify PUT/DELETE missing IDs return 404.
- Lines 43–52: Try missing/extra fields, fee override, boolean/string/nonexistent IDs, invalid/negative/nonfinite/overprecise amounts, impossible dates, and sale-before-purchase. Require 400 and no sales written.
- Lines 53–68: Change the platform default after creating a sale; same-platform PUT must keep 10%. A platform switch snapshots 5% and yields $8 fee. Lookup output must reflect the new default independently of history.
- Lines 69–81: Require zero revenue margin 0 with a $100 loss, half-cent fee rounded up to $0.01, then recreate with a zero-fee default/zero shipping and require $60 profit.
- Lines 82–87: Reject editing a sale onto another item and reject moving purchase date after an existing sale. Both operations must return 400.

#### frontend/src/components/SaleForm.jsx

Reusable controlled sale form rendered by Inventory. Props provide current sale/item selection, fetched items/platforms, pending state, and parent save/cancel callbacks. It never fetches directly.

```text
  1 | import { useState } from 'react'
  2 | 
  3 | export default function SaleForm({ sale, itemId, items, platforms, busy, onSave, onCancel }) {
  4 |   const [values, setValues] = useState({
  5 |     item_id: sale?.item_id ?? itemId ?? '',
  6 |     platform_id: sale?.platform_id ?? '',
  7 |     sale_price: sale?.sale_price ?? '',
  8 |     shipping_cost: sale?.shipping_cost ?? '0.00',
  9 |     sale_date: sale?.sale_date ?? '',
 10 |   })
 11 |   const options = items.filter((item) => item.status === 'unsold' || item.id === sale?.item_id)
 12 |   const platform = platforms.find((entry) => entry.id === Number(values.platform_id))
 13 |   const fee = sale && Number(values.platform_id) === sale.platform_id ? sale.fee_percentage : platform?.fee_percentage
 14 |   function change(event) {
 15 |     setValues({ ...values, [event.target.name]: event.target.value })
 16 |   }
 17 |   function submit(event) {
 18 |     event.preventDefault()
 19 |     onSave({ ...values, item_id: Number(values.item_id), platform_id: Number(values.platform_id) })
 20 |   }
 21 |   return (
 22 |     <section className="panel form-panel" aria-labelledby="sale-form-title">
 23 |       <h2 id="sale-form-title">{sale ? 'Edit sale' : 'Record a sale'}</h2>
 24 |       <p className="muted">Marketplace fee: {fee ?? '—'}%. The fee percentage is saved with the sale.</p>
 25 |       <form onSubmit={submit}><fieldset disabled={busy}>
 26 |         <div className="form-grid">
 27 |           <div className="field"><label htmlFor="sale-item">Item</label>
 28 |             <select id="sale-item" name="item_id" value={values.item_id} onChange={change} disabled={Boolean(sale)} required autoFocus>
 29 |               <option value="">Choose an unsold item</option>
 30 |               {options.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
 31 |             </select>
 32 |           </div>
 33 |           <div className="field"><label htmlFor="sale-platform">Platform</label>
 34 |             <select id="sale-platform" name="platform_id" value={values.platform_id} onChange={change} required>
 35 |               <option value="">Choose a platform</option>
 36 |               {platforms.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
 37 |             </select>
 38 |           </div>
 39 |           <div className="field"><label htmlFor="sale-price">Sale price ($)</label>
 40 |             <input id="sale-price" name="sale_price" type="number" min="0" max="99999999.99" step="0.01" value={values.sale_price} onChange={change} required />
 41 |           </div>
 42 |           <div className="field"><label htmlFor="sale-shipping">Shipping cost ($)</label>
 43 |             <input id="sale-shipping" name="shipping_cost" type="number" min="0" max="99999999.99" step="0.01" value={values.shipping_cost} onChange={change} required />
 44 |           </div>
 45 |           <div className="field"><label htmlFor="sale-date">Sale date</label>
 46 |             <input id="sale-date" name="sale_date" type="date" value={values.sale_date} onChange={change} required />
 47 |           </div>
 48 |         </div>
 49 |         <div className="form-actions">
 50 |           <button className="primary" type="submit">{busy ? 'Saving…' : sale ? 'Save sale' : 'Record sale'}</button>
 51 |           <button type="button" onClick={onCancel}>Cancel</button>
 52 |         </div>
 53 |       </fieldset></form>
 54 |     </section>
 55 |   )
 56 | }
```

- Lines 1–3: Import local React state and declare the SaleForm component/props.
- Lines 4–10: Initialize item/platform IDs, sale price, shipping (default 0.00), and date from an existing sale or empty new-sale fields. Keep editable money/date values as strings.
- Lines 11–13: Offer unsold items plus the current sold item when editing. Find the selected platform from fetched data. Display the stored percentage on the same platform or the selected new default; the backend independently applies this rule.
- Lines 14–20: Copy state and update the control named by the event. On submit prevent navigation and send numeric item/platform IDs plus untouched price/shipping/date strings to the parent.
- Lines 21–26: Render a labeled panel and add/edit title. Explain the displayed fee snapshot. Bind form submission, disable the fieldset during writes, and start the responsive grid.
- Lines 27–32: Associate Item label/select, bind state, disable reassignment on edits, require a choice, and map eligible item records into keyed options.
- Lines 33–38: Associate Platform label/select, bind selection, require a platform, and map PostgreSQL-derived IDs/names to options without hardcoded marketplace choices.
- Lines 39–41: Bind the sale price input with nonnegative NUMERIC(10,2) limits and cent increments. This is client guidance, not a substitute for backend validation.
- Lines 42–44: Bind shipping using the same nonnegative monetary limits and required cent input.
- Lines 45–48: Bind required ISO sale date; close the grid. Backend additionally rejects dates before purchase.
- Lines 49–56: Render pending/create/edit submit text and a type=button Cancel callback; close actions, fieldset, form, panel, and component.

#### frontend/src/components/SalesTable.jsx

Presentational completed-sales table. Inventory passes fetched sales and mutation callbacks; the shared currency helper formats display only.

```text
  1 | import { currency } from '../api'
  2 | 
  3 | export default function SalesTable({ sales, busy, onEdit, onDelete }) {
  4 |   if (!sales.length) return <p className="empty">No sales yet. Record a sale when an item finds its next owner.</p>
  5 |   return (
  6 |     <div className="table-scroll"><table>
  7 |       <caption className="sr-only">Recorded sales and realized profits</caption>
  8 |       <thead><tr><th scope="col">Item</th><th scope="col">Platform</th><th scope="col">Sale price</th><th scope="col">Fee</th><th scope="col">Shipping</th><th scope="col">Net profit</th><th scope="col">Margin</th><th scope="col">Sold on</th><th scope="col">Actions</th></tr></thead>
  9 |       <tbody>{sales.map((sale) => <tr key={sale.id}>
 10 |         <td><strong>{sale.item_name}</strong></td><td>{sale.platform_name}</td>
 11 |         <td className="money">{currency(sale.sale_price)}</td><td>{currency(sale.platform_fee)}</td>
 12 |         <td>{currency(sale.shipping_cost)}</td><td className={Number(sale.net_profit) < 0 ? 'danger money' : 'money'}>{currency(sale.net_profit)}</td>
 13 |         <td>{sale.profit_margin}%</td><td><time dateTime={sale.sale_date}>{sale.sale_date}</time></td>
 14 |         <td><div className="row-actions">
 15 |           <button disabled={busy} onClick={() => onEdit(sale)} aria-label={`Edit sale for ${sale.item_name}`}>Edit sale</button>
 16 |           <button className="danger" disabled={busy} onClick={() => onDelete(sale)} aria-label={`Delete sale for ${sale.item_name}`}>Delete sale</button>
 17 |         </div></td>
 18 |       </tr>)}</tbody>
 19 |     </table></div>
 20 |   )
 21 | }
```

- Lines 1–4: Import the display formatter and receive sales/busy/onEdit/onDelete props. Return a helpful empty state when no sales exist.
- Lines 5–8: Render a scrollable semantic table with an accessible caption and headers for item, marketplace, revenue, fee, shipping, profit, margin, date, and actions.
- Lines 9–13: Map each sale to an ID-keyed row; render item/platform names, formatted financial fields, negative-profit emphasis, saved margin, and semantic sale date. No frontend profit computation is performed.
- Lines 14–21: Render uniquely named edit/delete buttons, disabled during mutations. Each invokes the parent callback with its sale. Close the rows/table/component.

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
 35 |     setPlatforms(nextPlatforms)
 36 |     setSales(nextSales)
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
104 |         {loading ? <p className="empty">Loading sales…</p> : <SalesTable sales={sales} busy={busy} onEdit={(sale) => openSale(sale)} onDelete={removeSale} />}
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

#### frontend/src/components/ItemTable.jsx

Existing inventory display component; Phase 3 adds a Sell action for unsold rows. Receives current records and callbacks from Inventory; no API state lives here.

```text
  1 | import { currency } from '../api'
  2 | 
  3 | export default function ItemTable({ items, busy, onEdit, onDelete, onRecordSale }) {
  4 |   if (items.length === 0) return <div className="empty"><h2>Your next find starts here.</h2><p>Add your first item to start tracking your inventory.</p></div>
  5 |   return (
  6 |     <div className="table-scroll">
  7 |       <table>
  8 |         <caption className="sr-only">Inventory items and purchase details</caption>
  9 |         <thead><tr><th scope="col">Item</th><th scope="col">Category</th><th scope="col">Purchase price</th><th scope="col">Purchased</th><th scope="col">Status</th><th scope="col">Actions</th></tr></thead>
 10 |         <tbody>
 11 |           {items.map((item) => (
 12 |             <tr key={item.id}>
 13 |               <td><strong>{item.name}</strong><span className="item-condition">{item.condition}</span></td>
 14 |               <td>{item.category_name}</td>
 15 |               <td className="money">{currency(item.purchase_price)}</td>
 16 |               <td><time dateTime={item.purchase_date}>{item.purchase_date}</time></td>
 17 |               <td><span className={`badge ${item.status}`}>{item.status === 'sold' ? 'Sold' : 'Unsold'}</span></td>
 18 |               <td><div className="row-actions">
 19 |                 {item.status === 'unsold' && <button disabled={busy} onClick={() => onRecordSale(item)} aria-label={`Record sale for ${item.name}`}>Sell</button>}
 20 |                 <button disabled={busy} onClick={() => onEdit(item)} aria-label={`Edit ${item.name}`}>Edit</button>
 21 |                 <button disabled={busy || item.status === 'sold'} onClick={() => onDelete(item)} className="danger" aria-label={`Delete ${item.name}`} title={item.status === 'sold' ? 'Delete the sale before deleting this item.' : 'Delete item'}>Delete</button>
 22 |               </div></td>
 23 |             </tr>
 24 |           ))}
 25 |         </tbody>
 26 |       </table>
 27 |     </div>
 28 |   )
 29 | }
```

- Lines 1–4: Import currency, accept items/busy/edit/delete/record-sale props, and show a useful empty state when appropriate.
- Lines 5–12: Render a scroll wrapper and semantic table, screen-reader caption, scoped headers, body, and ID-keyed rows.
- Lines 13–17: Display name/condition/category, currency purchase cost, ISO purchase date, and a text status badge derived from the backend status.
- Lines 18–29: For an unsold row show Sell and pass the item to onRecordSale. Render accessible Edit/Delete callbacks, disable conflicting writes, and disable sold-item deletion with an explanatory title. Close the map/table/component.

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

### 4. Architecture and integration walkthrough

Inventory → SaleForm state → saveSale/mutate → Fetch /api/sales → validate_sale → Item/Platform lookup → stored fee snapshot → COMMIT → sale_financials/JSON → refresh four datasets → sales table and derived item status. Deleting a sale commits DELETE without deleting Item. App error handlers roll back conflicts and return safe JSON.

### 5. Database explanation

Schema remains the four Phase 1 tables. Sale.item_id is unique; item/platform foreign keys use RESTRICT. Sale creation copies a current default into sales.fee_percentage. Same-platform edits preserve it; switching platforms copies the selected default. Sale.item/category/platform relationships drive serialization. INSERT/UPDATE/DELETE explicitly commit, integrity failures roll back. Example: $160 − $100 − $16 − $10 = $34; margin 21.25%. A zero sale price has 0.00% margin. Fees round half-up to cents before profit.

### 6. Tests executed

At the Phase 3 boundary: 19 backend tests passed (13 earlier + 6 sales tests); Vite build and lint passed. An initial missing brace in a test f-string was corrected before the passing run. Real-browser sales verification was deliberately completed in Phase 5, not claimed at this boundary.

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

Adds the sales create/read/update/delete portion of the 25-point mutation requirement and the dynamic platform dropdown. Exact calculations and preserved relationships support later report demonstrations.

### 11. Readiness for the next phase

Phase 3 is complete. The user explicitly approved continuation through all remaining phases, so no intermediate approval gate was required.
