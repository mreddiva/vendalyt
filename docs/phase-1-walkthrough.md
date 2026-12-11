# Phase 1 — Complete source walkthrough

Blank lines provide visual separation and have no runtime behavior. Each numbered listing below is the complete final file. The private backend/.env has the same two nonsecret lines as its template in this workspace; future credentials must never be copied into this document.

## backend/app.py

Application factory and CLI; imported by Flask and the tests; uses models.py and seed.py.

```text
  1 | import os
  2 | from pathlib import Path
  3 | 
  4 | import click
  5 | from dotenv import load_dotenv
  6 | from flask import Flask, jsonify
  7 | from sqlalchemy import text
  8 | from sqlalchemy.engine import make_url
  9 | from sqlalchemy.exc import SQLAlchemyError
 10 | 
 11 | from backend.models import db
 12 | 
 13 | 
 14 | def create_app(config=None):
 15 |     load_dotenv(Path(__file__).with_name(".env"))
 16 |     app = Flask(__name__)
 17 |     app.config.update(SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL"), SQLALCHEMY_TRACK_MODIFICATIONS=False)
 18 |     app.config.update(config or {})
 19 |     uri = app.config["SQLALCHEMY_DATABASE_URI"]
 20 |     if not uri or make_url(uri).drivername != "postgresql+psycopg":
 21 |         raise RuntimeError("Set DATABASE_URL to a postgresql+psycopg connection URL.")
 22 |     app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True, "connect_args": {"connect_timeout": 5}}
 23 |     db.init_app(app)
 24 | 
 25 |     @app.get("/api/health")
 26 |     def health():
 27 |         try:
 28 |             db.session.execute(text("SELECT 1"))
 29 |             return jsonify(status="ok", database="connected")
 30 |         except SQLAlchemyError:
 31 |             db.session.rollback()
 32 |             return jsonify(status="unavailable", database="unavailable"), 503
 33 | 
 34 |     @app.cli.command("init-db")
 35 |     def init_db():
 36 |         """Create missing tables without deleting existing records."""
 37 |         try:
 38 |             db.create_all()
 39 |         except SQLAlchemyError:
 40 |             raise click.ClickException("Database initialization failed; check your local configuration.") from None
 41 |         click.echo("Database tables initialized; existing records preserved.")
 42 | 
 43 |     @app.cli.command("seed")
 44 |     def seed_command():
 45 |         """Insert missing sample records in one transaction."""
 46 |         from backend.seed import seed_data
 47 |         try:
 48 |             seed_data()
 49 |         except SQLAlchemyError:
 50 |             db.session.rollback()
 51 |             raise click.ClickException("Seeding failed; no seed changes were committed.") from None
 52 |         click.echo("Sample data ready. Platform fees are illustrative only.")
 53 | 
 54 |     return app
```

- Lines 1–2: Import environment access and portable filesystem paths.
- Lines 3–11: Blank lines separate imports. Click formats CLI errors; dotenv loads configuration; Flask builds the app and JSON; text constructs a fixed SQL statement; make_url inspects the driver; SQLAlchemyError catches database failures; db is the shared extension from models.py.
- Lines 12–14: Separate the imports and declare the application factory. Optional config supports controlled test overrides.
- Lines 15–15: Load .env beside this source file; existing shell environment variables take priority.
- Lines 16–19: Construct Flask, configure the database URL, disable unused modification signals, apply optional overrides, and read the effective URL.
- Lines 20–23: Require PostgreSQL with psycopg; fail clearly if absent, check pooled connections before reuse, limit connection waits to five seconds, and bind db to this app.
- Lines 24–29: Register GET /api/health. Execute SELECT 1 through the real database session. Return a JSON object with HTTP 200 on success.
- Lines 30–32: Catch database errors, roll back the failed transaction, and return generic JSON with HTTP 503 without driver details.
- Lines 33–38: Register init-db and document it. create_all inspects model metadata and creates only missing tables.
- Lines 39–41: Convert initialization failures to a safe CLI error and suppress exception chaining; otherwise print confirmation.
- Lines 42–48: Register seed, explain its transaction, import its implementation only when invoked, and run it.
- Lines 49–52: Roll back database failures, return a safe CLI error, or print the illustrative-fee reminder on success.
- Lines 53–54: Return the configured app; importing this module alone does not create tables or seed data.

## backend/models.py

Shared ORM extension and four tables; imported by app.py, seed.py, and tests. Relationships connect records without storing redundant status.

```text
  1 | from flask_sqlalchemy import SQLAlchemy
  2 | 
  3 | 
  4 | db = SQLAlchemy()
  5 | 
  6 | 
  7 | class Category(db.Model):
  8 |     __tablename__ = "categories"
  9 |     id = db.Column(db.Integer, primary_key=True)
 10 |     name = db.Column(db.String(80), unique=True, nullable=False)
 11 |     __table_args__ = (db.CheckConstraint("length(trim(name)) > 0"),)
 12 | 
 13 | 
 14 | class Platform(db.Model):
 15 |     __tablename__ = "platforms"
 16 |     id = db.Column(db.Integer, primary_key=True)
 17 |     name = db.Column(db.String(80), unique=True, nullable=False)
 18 |     fee_percentage = db.Column(db.Numeric(5, 2), nullable=False)
 19 |     __table_args__ = (
 20 |         db.CheckConstraint("length(trim(name)) > 0"),
 21 |         db.CheckConstraint("fee_percentage BETWEEN 0 AND 100"),
 22 |     )
 23 | 
 24 | 
 25 | class Item(db.Model):
 26 |     __tablename__ = "items"
 27 |     id = db.Column(db.Integer, primary_key=True)
 28 |     name = db.Column(db.String(160), nullable=False)
 29 |     category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False)
 30 |     purchase_price = db.Column(db.Numeric(10, 2), nullable=False)
 31 |     purchase_date = db.Column(db.Date, nullable=False)
 32 |     condition = db.Column(db.String(80), nullable=False)
 33 |     category = db.relationship("Category", backref=db.backref("items", passive_deletes="all"))
 34 |     sale = db.relationship("Sale", back_populates="item", uselist=False, passive_deletes="all")
 35 |     __table_args__ = (
 36 |         db.CheckConstraint("purchase_price >= 0 AND purchase_price <> 'NaN'::numeric"),
 37 |         db.CheckConstraint("length(trim(name)) > 0"),
 38 |         db.CheckConstraint("length(trim(condition)) > 0"),
 39 |     )
 40 | 
 41 | 
 42 | class Sale(db.Model):
 43 |     __tablename__ = "sales"
 44 |     id = db.Column(db.Integer, primary_key=True)
 45 |     item_id = db.Column(db.Integer, db.ForeignKey("items.id", ondelete="RESTRICT"), unique=True, nullable=False)
 46 |     platform_id = db.Column(db.Integer, db.ForeignKey("platforms.id", ondelete="RESTRICT"), nullable=False)
 47 |     sale_price = db.Column(db.Numeric(10, 2), nullable=False)
 48 |     fee_percentage = db.Column(db.Numeric(5, 2), nullable=False)
 49 |     shipping_cost = db.Column(db.Numeric(10, 2), nullable=False)
 50 |     sale_date = db.Column(db.Date, nullable=False)
 51 |     item = db.relationship("Item", back_populates="sale")
 52 |     platform = db.relationship("Platform", backref=db.backref("sales", passive_deletes="all"))
 53 |     __table_args__ = (
 54 |         db.CheckConstraint("sale_price >= 0 AND sale_price <> 'NaN'::numeric"),
 55 |         db.CheckConstraint("shipping_cost >= 0 AND shipping_cost <> 'NaN'::numeric"),
 56 |         db.CheckConstraint("fee_percentage BETWEEN 0 AND 100"),
 57 |     )
```

- Lines 1–6: Import Flask-SQLAlchemy, create one unbound extension, and separate top-level declarations with blank lines.
- Lines 7–11: Category maps to categories. id is its integer primary key. name is a required unique string of at most 80 characters; a CHECK rejects whitespace-only names.
- Lines 12–18: Platform maps to platforms with an integer primary key, unique required name, and exact NUMERIC(5,2) default fee.
- Lines 19–24: The table constraint tuple rejects blank platform names and fees outside the inclusive 0–100 range. Closing syntax and blank lines complete the class.
- Lines 25–29: Item maps to items with a primary key, required 160-character name, and required category foreign key. RESTRICT blocks deleting a referenced category.
- Lines 30–32: Store an exact NUMERIC(10,2) purchase price, a DATE purchase date, and required condition text.
- Lines 33–34: category exposes the parent object and Category.items the children. sale returns one Sale or None; back_populates pairs it with Sale.item. passive_deletes="all" lets PostgreSQL enforce deletion restrictions rather than having the ORM null child foreign keys.
- Lines 35–41: CHECK constraints reject negative or NaN purchase prices, blank item names, and blank conditions. PostgreSQL-specific NaN syntax is intentional because PostgreSQL is required.
- Lines 42–46: Sale maps to sales with a primary key. Its required item foreign key is UNIQUE, preventing two sales for one item; its required platform foreign key identifies the marketplace. Both use RESTRICT.
- Lines 47–50: Store exact sale price, historical fee percentage, shipping cost, and sale date. All are required. Fee is a stored snapshot, not a computed reference to the current platform default.
- Lines 51–52: item traverses to the sold item; platform traverses to its marketplace. Platform.sales is the reverse collection; deletion is delegated to database restrictions.
- Lines 53–57: Sale CHECK constraints reject negative/NaN price and shipping, and fees outside 0–100. Numeric precision bounds large/infinite values. The tuple closes the class definition.

## backend/seed.py

Sample data kept separate from app behavior; seed_command calls seed_data using the shared app context and transaction.

```text
  1 | from datetime import date
  2 | from decimal import Decimal
  3 | 
  4 | from backend.models import Category, Item, Platform, db
  5 | 
  6 | 
  7 | def seed_data():
  8 |     for name in ("Electronics", "Clothing", "Sneakers", "Collectibles", "Accessories"):
  9 |         if db.session.scalar(db.select(Category).filter_by(name=name)) is None:
 10 |             db.session.add(Category(name=name))
 11 |     for name, fee in (("eBay", "10.00"), ("Poshmark", "20.00"), ("Depop", "10.00"), ("Facebook Marketplace", "0.00")):
 12 |         if db.session.scalar(db.select(Platform).filter_by(name=name)) is None:
 13 |             db.session.add(Platform(name=name, fee_percentage=Decimal(fee)))
 14 |     db.session.flush()
 15 |     for name, category_name, price in (("Demo sneakers", "Sneakers", "100.00"), ("Demo headphones", "Electronics", "40.00")):
 16 |         category = db.session.scalar(db.select(Category).filter_by(name=category_name))
 17 |         if db.session.scalar(db.select(Item).filter_by(name=name, category_id=category.id)) is None:
 18 |             db.session.add(Item(name=name, category_id=category.id, purchase_price=Decimal(price), purchase_date=date(2026, 11, 1), condition="Used - good"))
 19 |     db.session.commit()
```

- Lines 1–6: Import date and exact Decimal; import only the models that receive sample rows and the shared session. Blank lines separate imports from behavior.
- Lines 7–10: Declare seed_data. For each sample category, SELECT by name and INSERT only if missing. add schedules a row; it does not commit.
- Lines 11–13: Loop through illustrative platform defaults. Query by name, preserve existing records, and construct exact Decimal values from strings for new rows.
- Lines 14–14: Flush pending INSERTs to PostgreSQL to allocate primary keys without committing the transaction.
- Lines 15–18: For each demo item, query its category and check the item name/category pair. Insert missing items using the category ID, exact purchase price, fixed date, and condition.
- Lines 19–19: Commit all seed changes atomically. On a database exception, app.py rolls back the whole batch.

## backend/tests/test_foundation.py

Standard-library unittest integration suite; imports the real app/models and needs running PostgreSQL. No SQLite substitute.

```text
  1 | import unittest
  2 | from datetime import date
  3 | from decimal import Decimal
  4 | from uuid import uuid4
  5 | from unittest.mock import patch
  6 | 
  7 | from sqlalchemy import inspect, text
  8 | from sqlalchemy.exc import IntegrityError, OperationalError
  9 | from sqlalchemy.orm import Session
 10 | 
 11 | from backend.app import create_app
 12 | from backend.models import Category, Item, Platform, Sale, db
 13 | 
 14 | 
 15 | class FoundationTests(unittest.TestCase):
 16 |     @classmethod
 17 |     def setUpClass(cls):
 18 |         cls.app = create_app({"TESTING": True})
 19 |         cls.context = cls.app.app_context()
 20 |         cls.context.push()
 21 | 
 22 |     @classmethod
 23 |     def tearDownClass(cls):
 24 |         db.session.remove()
 25 |         cls.context.pop()
 26 | 
 27 |     def setUp(self):
 28 |         self.connection = db.engine.connect()
 29 |         self.transaction = self.connection.begin()
 30 |         schema = "test_" + uuid4().hex
 31 |         self.connection.execute(text(f'CREATE SCHEMA "{schema}"'))
 32 |         self.connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
 33 |         db.metadata.create_all(self.connection)
 34 |         self.session = Session(self.connection)
 35 |         self.category = Category(name="Test category")
 36 |         self.platform = Platform(name="Test platform", fee_percentage=Decimal("10.00"))
 37 |         self.session.add_all([self.category, self.platform])
 38 |         self.session.flush()
 39 |         self.item = Item(name="Test item", category=self.category, purchase_price=Decimal("100.00"), purchase_date=date(2026, 11, 1), condition="Good")
 40 |         self.session.add(self.item)
 41 |         self.session.flush()
 42 | 
 43 |     def tearDown(self):
 44 |         self.session.close()
 45 |         self.transaction.rollback()
 46 |         self.connection.close()
 47 | 
 48 |     def sale(self, **changes):
 49 |         values = dict(item_id=self.item.id, platform_id=self.platform.id, sale_price=Decimal("160.00"), fee_percentage=Decimal("10.00"), shipping_cost=Decimal("10.00"), sale_date=date(2026, 11, 2))
 50 |         return Sale(**(values | changes))
 51 | 
 52 |     def reject(self, record):
 53 |         with self.assertRaises(IntegrityError):
 54 |             with self.session.begin_nested():
 55 |                 self.session.add(record)
 56 |                 self.session.flush()
 57 | 
 58 |     def test_tables_types_and_relationships(self):
 59 |         self.assertEqual(set(inspect(self.connection).get_table_names()), {"categories", "platforms", "items", "sales"})
 60 |         self.assertEqual(self.item.purchase_price, Decimal("100.00"))
 61 |         self.assertIsNone(self.item.sale)
 62 |         sale = self.sale()
 63 |         self.session.add(sale)
 64 |         self.session.flush()
 65 |         self.session.expire_all()
 66 |         self.assertEqual(self.item.sale.id, sale.id)
 67 |         self.assertEqual(sale.item.category.name, "Test category")
 68 |         self.assertEqual(sale.platform.name, "Test platform")
 69 |         self.assertEqual(inspect(self.connection).get_columns("sales")[3]["type"].scale, 2)
 70 | 
 71 |     def test_unique_and_foreign_keys(self):
 72 |         self.reject(Category(name="Test category"))
 73 |         self.reject(self.sale(item_id=2147483647))
 74 |         self.reject(self.sale(platform_id=2147483647))
 75 |         self.session.add(self.sale())
 76 |         self.session.flush()
 77 |         self.reject(self.sale())
 78 | 
 79 |     def test_invalid_values(self):
 80 |         for changes in ({"sale_price": Decimal("-1")}, {"shipping_cost": Decimal("-1")}, {"fee_percentage": Decimal("101")}, {"fee_percentage": Decimal("-1")}, {"sale_price": Decimal("NaN")}, {"sale_date": None}):
 81 |             with self.subTest(changes=changes):
 82 |                 self.reject(self.sale(**changes))
 83 |         self.reject(Platform(name="Bad", fee_percentage=Decimal("101")))
 84 |         self.reject(Category(name="  "))
 85 |         for changes in ({"purchase_price": Decimal("-1")}, {"category_id": 2147483647}, {"name": ""}, {"condition": " "}, {"purchase_date": None}):
 86 |             values = dict(name="Bad item", category_id=self.category.id, purchase_price=Decimal("1"), purchase_date=date(2026, 11, 1), condition="Good")
 87 |             self.reject(Item(**(values | changes)))
 88 | 
 89 |     def test_history_and_restricted_deletion(self):
 90 |         sale = self.sale()
 91 |         self.session.add(sale)
 92 |         self.session.flush()
 93 |         self.platform.fee_percentage = Decimal("20.00")
 94 |         self.session.flush()
 95 |         self.session.refresh(sale)
 96 |         self.assertEqual(sale.fee_percentage, Decimal("10.00"))
 97 |         for record in (self.item, self.category, self.platform):
 98 |             with self.assertRaises(IntegrityError):
 99 |                 with self.session.begin_nested():
100 |                     self.session.delete(record)
101 |                     self.session.flush()
102 |         self.session.delete(sale)
103 |         self.session.flush()
104 |         self.session.expire_all()
105 |         self.assertIsNone(self.item.sale)
106 | 
107 |     def test_health_and_failure_response(self):
108 |         client = self.app.test_client()
109 |         response = client.get("/api/health")
110 |         self.assertEqual(response.status_code, 200)
111 |         self.assertEqual(response.json, {"status": "ok", "database": "connected"})
112 |         with patch.object(db.session, "execute", side_effect=OperationalError("query", {}, Exception("private detail"))):
113 |             response = client.get("/api/health")
114 |         self.assertEqual(response.status_code, 503)
115 |         self.assertNotIn("private detail", response.get_data(as_text=True))
116 | 
117 |     def test_configuration(self):
118 |         self.assertEqual(db.engine.dialect.name, "postgresql")
119 |         with self.assertRaises(RuntimeError):
120 |             create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://"})
121 | 
122 | 
123 | if __name__ == "__main__":
124 |     unittest.main()
```

- Lines 1–5: Import the test framework, fixture dates, exact decimals, random identifiers, and controlled mocking.
- Lines 6–12: Separate imports, then import database inspection, SQL text, expected exception types, a connection-bound Session, and project modules.
- Lines 13–20: Declare the test class. Its class fixture creates a testing app and pushes an application context so Flask-SQLAlchemy can find its engine.
- Lines 21–25: The class teardown removes the Flask session and pops the context after all tests.
- Lines 26–34: Before each test, open a connection and transaction; construct a schema name from a trusted UUID; CREATE SCHEMA and SET LOCAL search_path; create model tables there and bind a Session. Identifiers are generated internally, never from user input; ordinary ORM values use parameters.
- Lines 35–41: Create category/platform fixtures, flush to obtain their IDs, then create and flush an item with an exact purchase price and category relationship.
- Lines 42–46: After each test, close its Session, roll back the outer transaction (including schema and tables), and close the connection. Existing application tables are untouched.
- Lines 47–50: The sale helper builds a valid fixture; keyword overrides replace selected fields through dictionary union. It returns an unsaved ORM object.
- Lines 51–56: The reject helper expects IntegrityError. A nested transaction creates a SAVEPOINT; flush triggers real constraints. Failure rolls back only the savepoint so more invalid cases can be checked.
- Lines 57–61: Check exactly four tables in the isolated schema, an exact purchase value, and an initially unsold item.
- Lines 62–69: Insert a sale, flush it, expire cached objects, then reload relationships through SQL queries. Check sale-to-item-to-category, sale-to-platform, and the sale-price NUMERIC scale.
- Lines 70–77: Reject duplicate categories, nonexistent item and platform IDs, and a second sale for the same item after inserting the first valid sale.
- Lines 78–87: Use subtests for negative amounts, out-of-range fees, NaN, and null sale dates. Also reject an invalid platform fee, blank category, negative purchase price, invalid category ID, blank item name/condition, and missing purchase date.
- Lines 88–96: Insert a sale with a 10% snapshot, change the platform default to 20%, refresh the sale from PostgreSQL, and assert its stored fee remains 10%.
- Lines 97–105: Try deleting the referenced item, category, and platform inside savepoints and require integrity failures. Explicitly delete the sale, expire cached objects, and verify the item now has no sale.
- Lines 106–111: Use Flask test_client to call the actual health route. Check HTTP 200 and the exact successful JSON response while PostgreSQL is available.
- Lines 112–115: Inject a database exception with a private detail, call health again, require HTTP 503, and assert the private detail is absent from the response. This tests the handler, not a real server outage.
- Lines 116–120: Verify the actual configured dialect is PostgreSQL and explicitly reject a SQLite configuration.
- Lines 121–124: Blank lines separate the executable guard; unittest.main runs discovery when this source is executed as the main module.

## .gitignore

Root exclusions prevent accidentally tracking secrets, dependencies, generated output, and database files.

```text
  1 | .env
  2 | .env.*
  3 | !.env.example
  4 | .venv/
  5 | __pycache__/
  6 | *.py[cod]
  7 | node_modules/
  8 | dist/
  9 | .pgdata/
 10 | *.log
```

- Lines 1–3: Ignore .env variants while explicitly allowing the nonsecret .env.example template.
- Lines 4–6: Ignore virtual environments, Python bytecode caches, and compiled Python files.
- Lines 7–10: Ignore npm dependencies, build output, the project-local PostgreSQL cluster, and logs.

## backend/requirements.txt

Direct dependencies pinned to the versions installed and tested; pip consumes this file.

```text
  1 | Flask==3.1.3
  2 | Flask-SQLAlchemy==3.1.1
  3 | SQLAlchemy==2.1.8
  4 | psycopg[binary]==3.3.8
  5 | python-dotenv==1.2.4
```

- Lines 1–1: Flask provides HTTP routing and CLI integration.
- Lines 2–2: Flask-SQLAlchemy integrates sessions and model metadata with Flask.
- Lines 3–3: SQLAlchemy provides the ORM, SQL expressions, and database engine.
- Lines 4–4: psycopg with its binary extra is the PostgreSQL driver; binary avoids requiring a local compiler.
- Lines 5–5: python-dotenv reads local environment configuration.

## backend/.env.example

Nonsecret local configuration template; copy to backend/.env. app.py loads the copy.

```text
  1 | # Local development only; set your own PostgreSQL connection URL.
  2 | DATABASE_URL=postgresql+psycopg:///vendalyt?host=/private/tmp&port=5433
```

- Lines 1–1: Comment identifies this as development-only configuration.
- Lines 2–2: DATABASE_URL selects psycopg, the vendalyt database, a local Unix socket directory, and port 5433; no password is embedded.

## Why these choices fit CS 348

Four tables keep lookup data normalized. Primary keys identify records; foreign
keys enforce valid relationships; a unique sale item key enforces one sale per
item even if application checks are bypassed. A redundant sold flag could drift
out of sync, so sale existence defines status. A cascade delete would erase
financial history, so RESTRICT requires explicit sale deletion instead.

PostgreSQL NUMERIC plus Decimal avoids binary floating-point errors. A sale fee
snapshot preserves history when defaults change. No calculations or snapshot
creation API is implemented until Phase 3. Fixed example fees avoid implying
current marketplace policies.

An app factory supports configuration tests and Flask CLI reuse without global
startup side effects. create_all is enough for a fresh course schema; a migration
tool is an alternative when deployed schemas evolve. It does not alter existing
tables. unittest avoids another dependency. Tests use real PostgreSQL so foreign
keys, NUMERIC, CHECKs, and transactional DDL are tested as deployed.

## SQLAlchemy and SQL equivalents

`db.select(Category).filter_by(name=name)` is approximately:

```sql
SELECT id, name FROM categories WHERE name = :name;
INSERT INTO items (name, category_id, purchase_price, purchase_date, condition)
VALUES (:name, :category_id, :price, :date, :condition);
SELECT 1;
```

Values are bound parameters. add queues an object; flush sends INSERT/UPDATE/
DELETE statements and obtains IDs without committing; commit makes all seed
changes durable. rollback cancels failed work. Relationships issue SELECTs as
needed when accessed. Tests expire cached attributes to force database reloads.
Nested transactions issue SAVEPOINT and ROLLBACK TO SAVEPOINT on invalid writes.
The outer test rollback also undoes CREATE SCHEMA and CREATE TABLE.

## Actual data flow and integration

Flask CLI → backend.app.create_app → backend/.env → shared models.db engine.
init-db → db.create_all → four PostgreSQL tables.
seed → backend.seed.seed_data → SELECT existing names → pending ORM objects →
flush for IDs → item INSERTs → one COMMIT.
HTTP GET /api/health → health → db.session.execute(SELECT 1) → PostgreSQL →
HTTP 200 JSON; a database exception → rollback → HTTP 503 generic JSON.

Flask ↔ SQLAlchemy and SQLAlchemy ↔ PostgreSQL were tested together. React ↔
Flask and API response ↔ React are not applicable yet; no Phase 2 work was added.
There are no new React props, hooks, effects, or event handlers in Phase 1.

## Documentation and generated files

README.md contains setup commands, authentication assumptions, tests, schema
semantics, phase boundaries, and startup/shutdown instructions. It is prose,
not application source. This walkthrough contains numbered source plus teaching
notes and is not imported at runtime. backend/.venv and .pgdata are generated,
ignored local artifacts; node_modules was repaired without changing frontend
source or the dependency manifest. No Git repository currently exists here.
