# Phase 2 — Complete source and teaching walkthrough

Phase 2 implements inventory CRUD only. Original Stage 1 examples were moved
unchanged into archive/stage-1 before implementation. The archive README lists
every original/destination path and a SHA-256 hash checked before/after moving.
The active package configuration, Vite setup, main.jsx, and Phase 1 database
foundation remain in use. Archived assets and old App.css are no longer imported.

Every created or modified application/test source file is reproduced below in
full with line numbers. Each explanation identifies the exact lines it covers.
Blank lines separate logical sections; closing braces/tags finish their enclosing
function, object, JSX expression, or CSS rule and add no separate behavior.
The database models and seed implementation were not modified this phase.
Documentation files are discussed at the end rather than recursively reproducing
this document inside itself.

## backend/app.py

Flask application factory, route registration, CLI, and safe error responses. Flask CLI/tests import create_app. The function imports blueprints from routes/items.py and routes/lookups.py, and uses the shared models.db extension.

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
 27 |     app.register_blueprint(items)
 28 |     app.register_blueprint(lookups)
 29 | 
 30 |     @app.errorhandler(HTTPException)
 31 |     def http_error(error):
 32 |         response = error.get_response()
 33 |         response.data = app.json.dumps({"error": error.description})
 34 |         response.content_type = "application/json"
 35 |         return response
 36 | 
 37 |     @app.errorhandler(IntegrityError)
 38 |     def integrity_error(error):
 39 |         db.session.rollback()
 40 |         return jsonify(error="The change conflicts with related records. Refresh and try again."), 409
 41 | 
 42 |     @app.errorhandler(SQLAlchemyError)
 43 |     def database_error(error):
 44 |         db.session.rollback()
 45 |         return jsonify(error="The database is unavailable. Please try again."), 503
 46 | 
 47 |     @app.get("/api/health")
 48 |     def health():
 49 |         try:
 50 |             db.session.execute(text("SELECT 1"))
 51 |             return jsonify(status="ok", database="connected")
 52 |         except SQLAlchemyError:
 53 |             db.session.rollback()
 54 |             return jsonify(status="unavailable", database="unavailable"), 503
 55 | 
 56 |     @app.cli.command("init-db")
 57 |     def init_db():
 58 |         """Create missing tables without deleting existing records."""
 59 |         try:
 60 |             db.create_all()
 61 |         except SQLAlchemyError:
 62 |             raise click.ClickException("Database initialization failed; check your local configuration.") from None
 63 |         click.echo("Database tables initialized; existing records preserved.")
 64 | 
 65 |     @app.cli.command("seed")
 66 |     def seed_command():
 67 |         """Insert missing sample records in one transaction."""
 68 |         from backend.seed import seed_data
 69 |         try:
 70 |             seed_data()
 71 |         except SQLAlchemyError:
 72 |             db.session.rollback()
 73 |             raise click.ClickException("Seeding failed; no seed changes were committed.") from None
 74 |         click.echo("Sample data ready. Platform fees are illustrative only.")
 75 | 
 76 |     return app
```

- Lines 1–2: Import os for environment variables and Path to locate configuration relative to this file.
- Lines 3–10: Separate standard-library imports; Click formats command-line errors, dotenv loads configuration, Flask/jsonify create HTTP behavior, text builds a fixed SQL statement, make_url inspects the database driver, IntegrityError distinguishes constraint conflicts, SQLAlchemyError handles general database errors, and HTTPException captures Flask validation/routing errors.
- Lines 11–14: Import the existing shared db object from models.py; blank lines separate imports from the application factory.
- Lines 15–20: create_app accepts optional config overrides. Load backend/.env without replacing existing shell values, construct Flask, set the database URI and disable modification signals, apply overrides, and read the effective URI.
- Lines 21–24: Require the PostgreSQL/psycopg driver, raise a safe configuration error if absent, enable pool health checks with a five-second connection timeout, and initialize db for this app.
- Lines 25–28: Import and register the inventory and lookup blueprints. These calls make their endpoint decorators part of this actual Flask application.
- Lines 29–35: Register a handler for HTTPException. Preserve the original response, including status and headers such as Allow, while replacing its body with a JSON error object and setting the content type.
- Lines 36–40: Register IntegrityError handling. Roll back failed writes before returning HTTP 409 with a safe conflict message; never include raw SQL or parameters.
- Lines 41–45: Register the broader SQLAlchemyError handler. Roll back the session and return a generic HTTP 503 database-failure message. The more specific IntegrityError handler wins for constraint conflicts.
- Lines 46–54: Keep the Phase 1 GET health route. Execute SELECT 1, return connected JSON on success, and roll back and return generic unavailable JSON with HTTP 503 on a database exception.
- Lines 55–63: Keep the init-db command and its docstring. create_all creates only missing tables; a failure becomes a safe Click error, otherwise print confirmation. Existing data is not deleted.
- Lines 64–74: Keep the seed CLI command. Import seed_data only when needed, invoke it, roll back database failures and suppress exception chaining, or print the illustrative-fee reminder on success.
- Lines 75–76: Return the configured application. Importing the module does not automatically initialize or seed the database.

## backend/routes/items.py

Inventory blueprint; imported and registered by app.py. It validates HTTP JSON, queries models.Category/Item, serializes records, and commits writes through models.db. React api.js reaches these functions through Vite.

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
 88 |     for field, value in values.items():
 89 |         setattr(item, field, value)
 90 |     db.session.commit()
 91 |     return jsonify(serialize_item(item))
 92 | 
 93 | 
 94 | @items.delete("/<int:item_id>")
 95 | def delete_item(item_id):
 96 |     item = find_item(item_id)
 97 |     if item.sale is not None:
 98 |         abort(409, description="This item has a sale. Delete its sale before deleting the item.")
 99 |     db.session.delete(item)
100 |     db.session.commit()
101 |     return "", 204
```

- Lines 1–3: Import regular expressions, calendar dates, exact Decimal values, and the exception for invalid decimal operations.
- Lines 4–8: Separate import groups. Blueprint groups routes; abort raises HTTP errors; jsonify returns JSON; request reads the body. joinedload fetches related objects with the item query. Import the existing category/item models and shared session.
- Lines 9–12: Create an items blueprint rooted at /api/items. FIELDS is the exact editable-field set accepted by both POST and PUT.
- Lines 13–18: Declare validate_item(data). Reject non-object JSON and missing/extra fields with HTTP 400, then prepare a new dictionary of validated values. PUT intentionally requires a complete editable representation.
- Lines 19–23: Validate name and condition with their database length limits, reject non-text/blank/oversized values, strip surrounding whitespace, and store normalized values.
- Lines 24–29: Read category_id; require a positive 32-bit JSON integer and explicitly reject booleans. db.session.get looks up categories by primary key, returning None for a nonexistent category. Store only a verified foreign-key ID.
- Lines 30–34: Start guarded money parsing. Allow strings or JSON numbers but reject booleans and containers; construct Decimal from the textual representation rather than performing binary floating-point arithmetic.
- Lines 35–39: Require finite amounts within NUMERIC(10,2) range and at most two fractional digits. Quantize accepted values to cents. Invalid decimal syntax/range/precision becomes a useful HTTP 400 response; excess precision is rejected instead of silently rounded.
- Lines 40–47: Require an exact ASCII YYYY-MM-DD date string, parse it to a Python date, reject impossible calendar dates, and return the validated values dictionary.
- Lines 48–55: Declare serialize_item(item). Start a JSON-ready dictionary with item primary key, name, category foreign key, and related category name.
- Lines 56–60: Serialize money as a two-decimal string and dates as ISO text. Include condition, and derive status from whether the sale relationship exists; close the dictionary.
- Lines 61–67: find_item(item_id) loads items by primary key and raises HTTP 404 when absent. Otherwise return the ORM object to a mutation handler.
- Lines 68–73: GET /api/items builds a SELECT ordered by newest ID. joinedload loads category and zero-or-one sale in the same query, avoiding per-row lookup queries. Serialize every returned Item into a JSON array.
- Lines 74–81: POST /api/items parses and validates JSON, unpacks normalized fields into Item, adds it to the session, commits its INSERT, and returns its representation with HTTP 201. Exceptions propagate to app.py, which rolls back database failures.
- Lines 82–91: PUT /api/items/<id> first loads the item, validates the complete body before changing attributes, assigns only allowed validated fields, commits the UPDATE, and returns the updated representation with HTTP 200.
- Lines 92–101: DELETE /api/items/<id> returns 404 for missing items. If a sale exists, return 409 to protect history. Otherwise schedule DELETE, commit, and return HTTP 204 with an empty body. The database foreign key also prevents a concurrent sale from being silently deleted.

## backend/routes/lookups.py

Category lookup blueprint; imported by app.py and called by Inventory.jsx through api.js. Reads the categories table, never a hardcoded React list.

```text
  1 | from flask import Blueprint, jsonify
  2 | 
  3 | from backend.models import Category, db
  4 | 
  5 | 
  6 | lookups = Blueprint("lookups", __name__, url_prefix="/api")
  7 | 
  8 | 
  9 | @lookups.get("/categories")
 10 | def list_categories():
 11 |     categories = db.session.scalars(db.select(Category).order_by(Category.name)).all()
 12 |     return jsonify([{"id": category.id, "name": category.name} for category in categories])
```

- Lines 1–5: Import Blueprint/jsonify and the existing Category/db objects. Blank lines separate imports from declarations.
- Lines 6–8: Create the lookups blueprint with /api prefix and separate its route declaration.
- Lines 9–12: Register GET /api/categories. SELECT categories ordered by name, extract ORM objects with scalars, and return an array of numeric IDs and text names. This read needs no commit.

## frontend/src/api.js

Shared Fetch and display helpers; Inventory.jsx imports api and ItemTable.jsx imports currency. Relative /api requests go through the Vite proxy to Flask.

```text
  1 | export async function api(path, options = {}) {
  2 |   let response
  3 |   try {
  4 |     response = await fetch(`/api${path}`, {
  5 |       ...options,
  6 |       headers: { 'Content-Type': 'application/json', ...options.headers },
  7 |     })
  8 |   } catch (error) {
  9 |     if (error.name === 'AbortError') throw error
 10 |     throw new Error('Cannot reach Vendalyt. Check your connection and try again.')
 11 |   }
 12 |   if (response.status === 204) return null
 13 |   let data
 14 |   try {
 15 |     data = await response.json()
 16 |   } catch {
 17 |     throw new Error('The server returned an unreadable response. Please try again.')
 18 |   }
 19 |   if (!response.ok) throw new Error(data.error || 'The request failed. Please try again.')
 20 |   return data
 21 | }
 22 | 
 23 | export const currency = (value) => new Intl.NumberFormat('en-US', {
 24 |   style: 'currency', currency: 'USD',
 25 | }).format(value)
```

- Lines 1–3: Export an asynchronous request helper with optional Fetch options; declare a response variable and start network-error handling.
- Lines 4–7: Fetch the relative /api path; forward method, body, and abort signal; send JSON content type while allowing caller header overrides.
- Lines 8–11: Preserve AbortError so effect cleanup stays silent; convert other network failures into a user-facing connection message.
- Lines 12–13: Return null for successful no-content DELETE responses without trying to parse JSON; declare the parsed-data variable otherwise.
- Lines 14–18: Read JSON and replace an unreadable/non-JSON response with a helpful error instead of leaking a parsing exception.
- Lines 19–21: Turn non-success HTTP responses into errors using the backend error field when present; otherwise return the parsed result and close the function.
- Lines 22–25: Export a USD currency formatter using Intl.NumberFormat for table display. Monetary calculations and database storage remain on the backend.

## frontend/src/components/ItemForm.jsx

Reusable add/edit form, rendered by Inventory.jsx. Props supply the existing item, database categories, pending state, save callback, and cancel callback. No network request happens inside this component.

```text
  1 | import { useState } from 'react'
  2 | 
  3 | export default function ItemForm({ item, categories, busy, onSave, onCancel }) {
  4 |   const [values, setValues] = useState({
  5 |     name: item?.name ?? '',
  6 |     category_id: item?.category_id ?? '',
  7 |     purchase_price: item?.purchase_price ?? '',
  8 |     purchase_date: item?.purchase_date ?? '',
  9 |     condition: item?.condition ?? '',
 10 |   })
 11 |   function change(event) {
 12 |     setValues({ ...values, [event.target.name]: event.target.value })
 13 |   }
 14 |   function submit(event) {
 15 |     event.preventDefault()
 16 |     onSave({ ...values, category_id: Number(values.category_id) })
 17 |   }
 18 |   return (
 19 |     <section className="panel form-panel" aria-labelledby="form-title">
 20 |       <h2 id="form-title">{item ? 'Edit item' : 'Add an inventory item'}</h2>
 21 |       <p className="muted">Keep the details that matter, from purchase to sale.</p>
 22 |       <form onSubmit={submit}>
 23 |         <fieldset disabled={busy}>
 24 |           <div className="form-grid">
 25 |             <div className="field"><label htmlFor="name">Item name</label>
 26 |               <input id="name" name="name" value={values.name} onChange={change} maxLength={160} required autoFocus />
 27 |             </div>
 28 |             <div className="field"><label htmlFor="category_id">Category</label>
 29 |               <select id="category_id" name="category_id" value={values.category_id} onChange={change} required>
 30 |                 <option value="">Choose a category</option>
 31 |                 {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
 32 |               </select>
 33 |             </div>
 34 |             <div className="field"><label htmlFor="purchase_price">Purchase price ($)</label>
 35 |               <input id="purchase_price" name="purchase_price" type="number" min="0" max="99999999.99" step="0.01" value={values.purchase_price} onChange={change} required />
 36 |             </div>
 37 |             <div className="field"><label htmlFor="purchase_date">Purchase date</label>
 38 |               <input id="purchase_date" name="purchase_date" type="date" value={values.purchase_date} onChange={change} required />
 39 |             </div>
 40 |             <div className="field"><label htmlFor="condition">Condition</label>
 41 |               <input id="condition" name="condition" placeholder="e.g. Used - good" maxLength={80} value={values.condition} onChange={change} required />
 42 |             </div>
 43 |           </div>
 44 |           <div className="form-actions">
 45 |             <button type="submit" className="primary">{busy ? 'Saving…' : item ? 'Save changes' : 'Add item'}</button>
 46 |             <button type="button" onClick={onCancel}>Cancel</button>
 47 |           </div>
 48 |         </fieldset>
 49 |       </form>
 50 |     </section>
 51 |   )
 52 | }
```

- Lines 1–3: Import useState and declare ItemForm with five props: item, categories, busy, onSave, and onCancel.
- Lines 4–10: Initialize one controlled values object from the selected item or empty strings. Optional chaining handles a new item; nullish coalescing preserves valid zero values. All five editable fields correspond to Flask FIELDS.
- Lines 11–13: The shared change handler copies current values and replaces the field identified by the input name. DOM values remain strings during typing.
- Lines 14–17: Prevent native page navigation on submit and call the parent save handler with all values. Convert category_id to a JSON integer; leave the price string intact for Decimal parsing.
- Lines 18–24: Return a labeled form section with an add/edit heading, supporting text, submit handler, and fieldset disabled during saves. Start the responsive field grid.
- Lines 25–27: Explicitly associate Item name label with the name input. Bind value/onChange to state, limit length to 160, require a value, and focus the control when the form mounts.
- Lines 28–33: Associate the Category label with its select, bind it to state, include an empty required placeholder, and map categories from the parent into keyed option elements using database IDs/names. No category choices are hardcoded.
- Lines 34–36: Bind purchase price to a required numeric input with zero minimum, NUMERIC(10,2) maximum, and cent increments. The server independently validates these rules.
- Lines 37–39: Bind the required purchase date input to state; the date control supplies the ISO date string expected by Flask.
- Lines 40–43: Bind required condition text, show an example placeholder, and enforce the 80-character client limit. Close its wrapper and the field grid.
- Lines 44–48: Render action buttons. Submit text reflects pending/add/edit state; Cancel is type=button so it does not submit and invokes onCancel. Close actions and the disabled fieldset.
- Lines 49–52: Close the form, section, JSX expression, and component definition.

## frontend/src/components/ItemTable.jsx

Presentational inventory table. Inventory.jsx owns data and mutation handlers. This component imports only the currency formatter; it has no local state/effects/API calls.

```text
  1 | import { currency } from '../api'
  2 | 
  3 | export default function ItemTable({ items, busy, onEdit, onDelete }) {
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
 19 |                 <button disabled={busy} onClick={() => onEdit(item)} aria-label={`Edit ${item.name}`}>Edit</button>
 20 |                 <button disabled={busy || item.status === 'sold'} onClick={() => onDelete(item)} className="danger" aria-label={`Delete ${item.name}`} title={item.status === 'sold' ? 'Delete the sale before deleting this item.' : 'Delete item'}>Delete</button>
 21 |               </div></td>
 22 |             </tr>
 23 |           ))}
 24 |         </tbody>
 25 |       </table>
 26 |     </div>
 27 |   )
 28 | }
```

- Lines 1–3: Import currency and receive items, busy, onEdit, and onDelete as props.
- Lines 4–7: If no items exist, render an explicit empty state. Otherwise wrap a semantic table in a horizontally scrollable container.
- Lines 8–10: Provide a screen-reader caption and scoped column headers for item, category, purchase price, date, status, and actions; start the table body.
- Lines 11–14: Map each item to a row keyed by its primary key. Render item name, condition, and the category_name supplied by Flask. React renders text safely rather than interpreting it as HTML.
- Lines 15–17: Format purchase price as USD, display the unchanged ISO date in a semantic time element, and show a text status badge based on the backend-derived status.
- Lines 18–21: Render named action buttons in a flex wrapper. Both are disabled while saving; Delete is also disabled for sold items and explains why through its title. Clicks call parent callbacks with this row’s item.
- Lines 22–28: Close the row mapping, body, table, scroll wrapper, returned JSX, and component.

## frontend/src/pages/Inventory.jsx

Page/controller rendered by App.jsx. It owns fetched records, form selection, loading/error/success state, and mutation requests, then passes data/callbacks to ItemForm and ItemTable.

```text
  1 | import { useEffect, useState } from 'react'
  2 | import { api } from '../api'
  3 | import ItemForm from '../components/ItemForm'
  4 | import ItemTable from '../components/ItemTable'
  5 | 
  6 | function fetchInventory(signal) {
  7 |   return Promise.all([api('/items', { signal }), api('/categories', { signal })])
  8 | }
  9 | 
 10 | export default function Inventory() {
 11 |   const [items, setItems] = useState([])
 12 |   const [categories, setCategories] = useState([])
 13 |   const [loading, setLoading] = useState(true)
 14 |   const [busy, setBusy] = useState(false)
 15 |   const [error, setError] = useState('')
 16 |   const [message, setMessage] = useState('')
 17 |   const [form, setForm] = useState(null)
 18 |   async function refresh() {
 19 |     const [nextItems, nextCategories] = await fetchInventory()
 20 |     setItems(nextItems)
 21 |     setCategories(nextCategories)
 22 |   }
 23 |   useEffect(() => {
 24 |     const controller = new AbortController()
 25 |     fetchInventory(controller.signal).then(([nextItems, nextCategories]) => {
 26 |       setItems(nextItems)
 27 |       setCategories(nextCategories)
 28 |     }).catch((failure) => {
 29 |       if (failure.name !== 'AbortError') setError(failure.message)
 30 |     }).finally(() => {
 31 |       if (!controller.signal.aborted) setLoading(false)
 32 |     })
 33 |     return () => controller.abort()
 34 |   }, [])
 35 |   async function reload() {
 36 |     setLoading(true)
 37 |     setError('')
 38 |     try { await refresh() } catch (failure) { setError(failure.message) }
 39 |     finally { setLoading(false) }
 40 |   }
 41 |   async function mutate(path, method, body, confirmation) {
 42 |     setBusy(true)
 43 |     setError('')
 44 |     setMessage('')
 45 |     let saved = false
 46 |     try {
 47 |       await api(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) })
 48 |       saved = true
 49 |       setForm(null)
 50 |       setMessage(confirmation)
 51 |       await refresh()
 52 |     } catch (failure) {
 53 |       setError(saved ? `Your change was saved, but the list could not refresh. ${failure.message} Use Refresh to reload it.` : failure.message)
 54 |     } finally { setBusy(false) }
 55 |   }
 56 |   function save(values) {
 57 |     mutate(form.item ? `/items/${form.item.id}` : '/items', form.item ? 'PUT' : 'POST', values, form.item ? 'Item updated.' : 'Item added.')
 58 |   }
 59 |   function remove(item) {
 60 |     if (window.confirm(`Delete “${item.name}”? This cannot be undone.`)) {
 61 |       mutate(`/items/${item.id}`, 'DELETE', null, 'Item deleted.')
 62 |     }
 63 |   }
 64 |   return (
 65 |     <>
 66 |       <header className="page-header">
 67 |         <div><p className="eyebrow">YOUR RESELLING WORKSPACE</p><h1>Inventory</h1><p className="muted">Every find, organized. Every purchase, accounted for.</p></div>
 68 |         <button className="primary" disabled={loading || busy || categories.length === 0} onClick={() => { setForm({ item: null }); setMessage(''); }}>+ Add item</button>
 69 |       </header>
 70 |       {error && <div className="notice error" role="alert">{error}</div>}
 71 |       {message && <div className="notice success" role="status">{message}</div>}
 72 |       {form && <ItemForm key={form.item?.id ?? 'new'} item={form.item} categories={categories} busy={busy} onSave={save} onCancel={() => setForm(null)} />}
 73 |       <section className="panel" aria-labelledby="inventory-title" aria-busy={loading || busy}>
 74 |         <div className="panel-heading"><div><h2 id="inventory-title">Your items <span className="count">{items.length}</span></h2><p className="muted">Purchase details and current availability.</p></div><button disabled={loading || busy} onClick={reload}>Refresh</button></div>
 75 |         {loading ? <p className="empty" role="status">Loading your inventory…</p> : error && items.length === 0 ? <p className="empty">Inventory could not be loaded. Use Refresh to try again.</p> : <ItemTable items={items} busy={busy} onEdit={(item) => { setForm({ item }); setMessage(''); }} onDelete={remove} />}
 76 |       </section>
 77 |     </>
 78 |   )
 79 | }
```

- Lines 1–4: Import useEffect/useState, the API helper, and the reusable form/table components.
- Lines 5–8: fetchInventory(signal) starts independent items and categories GET requests together. Promise.all resolves only after both succeed and forwards an optional cancellation signal.
- Lines 9–17: Declare Inventory. Initialize records/category arrays, initial loading, mutation busy flag, error and success strings, and null form selection. form is null when closed or an object containing the item (null for add).
- Lines 18–22: refresh awaits both lookup/list requests and replaces the two state arrays with current server data. Mutations never fabricate local records.
- Lines 23–27: On mount, create an AbortController and load both arrays asynchronously. Populate items/categories only when the requests resolve.
- Lines 28–34: Report non-cancellation failures; end loading only if this effect has not been aborted. Return cleanup that cancels pending requests. The empty dependency array means load on mount, not on every render, and works with the existing StrictMode remount check.
- Lines 35–40: reload is the Refresh button handler. Mark loading, clear the old error, await a real refresh, show any new failure, and always release loading.
- Lines 41–45: mutate accepts path, HTTP method, optional body, and success text. Disable conflicting controls, clear notices, and track whether the write itself has succeeded.
- Lines 46–51: Send JSON for POST/PUT and no body for DELETE. After success, mark saved, close the form, show confirmation, and refetch PostgreSQL-backed data and categories.
- Lines 52–55: If the write succeeded but refresh failed, explicitly say the change was saved and advise Refresh; otherwise show the write error. Always release busy so the UI can recover.
- Lines 56–58: save chooses POST /items for a new item or PUT /items/<id> for editing, with matching success text. The validated form data is sent through mutate.
- Lines 59–63: remove opens a browser confirmation dialog. Only accepting it sends DELETE for the item ID; cancellation leaves the record untouched.
- Lines 64–69: Render the page heading, description, and Add button. Disable Add until categories are loaded and while saving. Opening add mode creates form selection and clears old success text.
- Lines 70–72: Render errors as alerts and success notices as live status messages. Render ItemForm only while selected. Its key remounts state when the selected item changes; pass current categories, busy, save, and cancel callbacks.
- Lines 73–75: Render a labeled inventory section with aria-busy, item count, and Refresh button. Show loading, a load-failure message, or ItemTable as appropriate. Pass callbacks for edit selection and delete confirmation, keeping record ownership in this page.
- Lines 76–79: Close the inventory section, fragment, JSX expression, and component.

## frontend/src/App.jsx

Application shell imported by the unchanged main.jsx. It imports Inventory and provides brand, navigation, main content, and footer. Styling is loaded through main.jsx → index.css.

```text
  1 | import Inventory from './pages/Inventory'
  2 | 
  3 | export default function App() {
  4 |   return (
  5 |     <div className="app-shell">
  6 |       <header className="topbar">
  7 |         <a className="brand" href="/" aria-label="Vendalyt home"><span className="brand-mark" aria-hidden="true">V</span>vendalyt<span className="brand-dot">.</span></a>
  8 |         <span className="tagline">Track inventory. Understand profit. Sell smarter.</span>
  9 |       </header>
 10 |       <div className="workspace">
 11 |         <aside><p className="nav-label">WORKSPACE</p><nav aria-label="Main navigation"><a href="#inventory" aria-current="page"><span aria-hidden="true">▦</span> Inventory</a></nav><p className="sidebar-note">A little more organized.<br />A lot more in control.</p></aside>
 12 |         <main id="inventory"><Inventory /></main>
 13 |       </div>
 14 |       <footer>Vendalyt · Your inventory, in perspective.</footer>
 15 |     </div>
 16 |   )
 17 | }
```

- Lines 1–4: Import Inventory and declare/return the root React component. This component needs no state or effects.
- Lines 5–9: Render the shell and topbar. The brand link returns home, labels its destination, hides the decorative V from assistive technology, and displays the requested tagline.
- Lines 10–13: Render the workspace layout with a semantic sidebar and Main navigation landmark. Mark Inventory as the current page, hide its decorative icon, and place the actual Inventory component inside main#inventory.
- Lines 14–17: Render the footer and close the shell, JSX expression, and root component.

## frontend/vite.config.js

Existing Vite build/dev configuration; npm scripts consume it. React imports still use the established plugin. The only behavior added is development API forwarding.

```text
  1 | import react from '@vitejs/plugin-react'
  2 | import { defineConfig } from 'vite'
  3 | 
  4 | // https://vite.dev/config/
  5 | export default defineConfig({
  6 |   plugins: [react()],
  7 |   server: { proxy: { '/api': 'http://127.0.0.1:5001' } },
  8 | })
```

- Lines 1–4: Import the React plugin and defineConfig; retain the Vite configuration reference comment and separating blank line.
- Lines 5–8: Export Vite config, enable React, and proxy /api requests to Flask at 127.0.0.1:5001. Close configuration. Same-origin browser requests avoid a CORS dependency; this proxy is for the dev server, not static production hosting.

## frontend/index.html

Vite HTML entry; the browser loads it, then unchanged src/main.jsx mounts App into #root. Old demo favicon was archived and its reference removed.

```text
  1 | <!doctype html>
  2 | <html lang="en">
  3 |   <head>
  4 |     <meta charset="UTF-8" />
  5 |     <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  6 |     <meta name="description" content="Vendalyt — track inventory, understand profit, sell smarter." />
  7 |     <title>Vendalyt | Inventory</title>
  8 |   </head>
  9 |   <body>
 10 |     <div id="root"></div>
 11 |     <script type="module" src="/src/main.jsx"></script>
 12 |   </body>
 13 | </html>
```

- Lines 1–3: Declare HTML5, set document language to English, and start document metadata.
- Lines 4–7: Use UTF-8, enable mobile viewport sizing, describe Vendalyt, and set its browser-tab title. The old demo favicon link is absent so it cannot reference an archived file.
- Lines 8–13: Close head, open body, create the React root element, load main.jsx as a module, and close body/document.

## backend/tests/test_items.py

unittest route integration suite. Imports the real app/models and exercises PostgreSQL through Flask test_client; existing Phase 1 tests remain unchanged and run with this suite.

```text
  1 | import json
  2 | import unittest
  3 | from datetime import date
  4 | from decimal import Decimal
  5 | from unittest.mock import patch
  6 | from uuid import uuid4
  7 | 
  8 | from sqlalchemy import text
  9 | from sqlalchemy.exc import IntegrityError, OperationalError
 10 | 
 11 | from backend.app import create_app
 12 | from backend.models import Category, Item, Platform, Sale, db
 13 | 
 14 | 
 15 | class InventoryTests(unittest.TestCase):
 16 |     def setUp(self):
 17 |         self.app = create_app({"TESTING": True})
 18 |         self.context = self.app.app_context()
 19 |         self.context.push()
 20 |         self.engine = db.engine
 21 |         self.connection = self.engine.connect()
 22 |         self.transaction = self.connection.begin()
 23 |         schema = "test_" + uuid4().hex
 24 |         self.connection.execute(text(f'CREATE SCHEMA "{schema}"'))
 25 |         self.connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
 26 |         db.metadata.create_all(self.connection)
 27 |         db.engines[None] = self.connection
 28 |         db.session.configure(join_transaction_mode="create_savepoint")
 29 |         self.category = Category(name="API category")
 30 |         db.session.add(self.category)
 31 |         db.session.commit()
 32 |         self.category_id = self.category.id
 33 |         self.client = self.app.test_client()
 34 |         self.payload = dict(name="Test sneakers", category_id=self.category_id, purchase_price="100.10", purchase_date="2026-11-01", condition="Used - good")
 35 | 
 36 |     def tearDown(self):
 37 |         db.session.remove()
 38 |         db.session.configure(join_transaction_mode="conditional_savepoint")
 39 |         db.engines[None] = self.engine
 40 |         self.transaction.rollback()
 41 |         self.connection.close()
 42 |         self.engine.dispose()
 43 |         self.context.pop()
 44 | 
 45 |     def test_crud_and_reload(self):
 46 |         response = self.client.post("/api/items", json=self.payload)
 47 |         self.assertEqual(response.status_code, 201)
 48 |         item_id = response.json["id"]
 49 |         self.assertEqual(response.json["purchase_price"], "100.10")
 50 |         self.assertEqual(response.json["category_name"], "API category")
 51 |         self.assertEqual(response.json["status"], "unsold")
 52 |         db.session.remove()
 53 |         self.assertEqual(db.session.get(Item, item_id).purchase_price, Decimal("100.10"))
 54 |         updated = self.payload | dict(name="Edited sneakers", purchase_price="42.25")
 55 |         response = self.client.put(f"/api/items/{item_id}", json=updated)
 56 |         self.assertEqual(response.status_code, 200)
 57 |         self.assertEqual(response.json["name"], "Edited sneakers")
 58 |         db.session.remove()
 59 |         listed = self.client.get("/api/items").json
 60 |         self.assertEqual(listed[0]["purchase_price"], "42.25")
 61 |         self.assertEqual(listed[0]["purchase_date"], "2026-11-01")
 62 |         response = self.client.delete(f"/api/items/{item_id}")
 63 |         self.assertEqual(response.status_code, 204)
 64 |         self.assertEqual(response.data, b"")
 65 |         db.session.remove()
 66 |         self.assertIsNone(db.session.get(Item, item_id))
 67 |         self.assertEqual(self.client.get("/api/items").json, [])
 68 | 
 69 |     def test_dynamic_categories_and_changed_category(self):
 70 |         other = Category(name="A new database category")
 71 |         db.session.add(other)
 72 |         db.session.commit()
 73 |         response = self.client.get("/api/categories")
 74 |         self.assertEqual(response.status_code, 200)
 75 |         self.assertEqual(response.json[0], {"id": other.id, "name": other.name})
 76 |         created = self.client.post("/api/items", json=self.payload).json
 77 |         response = self.client.put(f'/api/items/{created["id"]}', json=self.payload | {"category_id": other.id})
 78 |         self.assertEqual(response.status_code, 200)
 79 |         self.assertEqual(response.json["category_name"], other.name)
 80 | 
 81 |     def test_invalid_requests_do_not_write(self):
 82 |         invalid = [None, [], "text", {}, self.payload | {"extra": "field"}]
 83 |         for field in self.payload:
 84 |             invalid.append({key: value for key, value in self.payload.items() if key != field})
 85 |         for field, value in (("name", " "), ("name", 3), ("name", "x" * 161), ("condition", None), ("condition", "x" * 81), ("category_id", True), ("category_id", "1"), ("category_id", -1), ("category_id", 2147483647), ("purchase_price", "-1"), ("purchase_price", "NaN"), ("purchase_price", "Infinity"), ("purchase_price", True), ("purchase_price", []), ("purchase_price", "1.001"), ("purchase_price", "100000000"), ("purchase_date", "2026-02-30"), ("purchase_date", "20261101"), ("purchase_date", 123)):
 86 |             invalid.append(self.payload | {field: value})
 87 |         for payload in invalid:
 88 |             with self.subTest(payload=payload):
 89 |                 response = self.client.post("/api/items", data=json.dumps(payload), content_type="application/json")
 90 |                 self.assertEqual(response.status_code, 400)
 91 |                 self.assertIn("error", response.json)
 92 |         self.assertEqual(self.client.get("/api/items").json, [])
 93 |         response = self.client.post("/api/items", data="{", content_type="application/json")
 94 |         self.assertEqual(response.status_code, 400)
 95 |         self.assertIn("error", response.json)
 96 |         self.assertEqual(self.client.post("/api/items", data="text").status_code, 415)
 97 | 
 98 |     def test_invalid_update_and_missing_records(self):
 99 |         item_id = self.client.post("/api/items", json=self.payload).json["id"]
100 |         response = self.client.put(f"/api/items/{item_id}", json=self.payload | {"purchase_price": "-1"})
101 |         self.assertEqual(response.status_code, 400)
102 |         self.assertEqual(self.client.get("/api/items").json[0]["purchase_price"], "100.10")
103 |         for method in (self.client.put, self.client.delete):
104 |             response = method("/api/items/2147483647", json=self.payload)
105 |             self.assertEqual(response.status_code, 404)
106 |             self.assertIn("error", response.json)
107 |         self.assertEqual(self.client.get("/api/unknown").status_code, 404)
108 | 
109 |     def test_zero_maximum_and_trimmed_text(self):
110 |         for price in ("0", "99999999.99"):
111 |             response = self.client.post("/api/items", json=self.payload | {"name": "  Example  ", "purchase_price": price})
112 |             self.assertEqual(response.status_code, 201)
113 |             self.assertEqual(response.json["name"], "Example")
114 |             self.assertEqual(response.json["purchase_price"], format(Decimal(price), ".2f"))
115 | 
116 |     def test_sold_item_cannot_be_deleted(self):
117 |         item_id = self.client.post("/api/items", json=self.payload).json["id"]
118 |         platform = Platform(name="Test platform", fee_percentage=Decimal("10"))
119 |         db.session.add(platform)
120 |         db.session.flush()
121 |         db.session.add(Sale(item_id=item_id, platform_id=platform.id, sale_price=Decimal("160"), fee_percentage=Decimal("10"), shipping_cost=Decimal("10"), sale_date=date(2026, 11, 2)))
122 |         db.session.commit()
123 |         self.assertEqual(self.client.get("/api/items").json[0]["status"], "sold")
124 |         self.assertEqual(self.client.delete(f"/api/items/{item_id}").status_code, 409)
125 |         self.assertIsNotNone(db.session.get(Item, item_id))
126 | 
127 |     def test_database_errors_are_safe_and_session_recovers(self):
128 |         for error, status in ((IntegrityError("query", {}, Exception("private detail")), 409), (OperationalError("query", {}, Exception("private detail")), 503)):
129 |             with patch.object(db.session, "commit", side_effect=error):
130 |                 response = self.client.post("/api/items", json=self.payload)
131 |             self.assertEqual(response.status_code, status)
132 |             self.assertNotIn("private detail", response.get_data(as_text=True))
133 |         self.assertEqual(self.client.get("/api/items").json, [])
134 |         self.assertEqual(self.client.post("/api/items", json=self.payload).status_code, 201)
135 | 
136 | 
137 | if __name__ == "__main__":
138 |     unittest.main()
```

- Lines 1–6: Import JSON encoding, unittest, fixture dates, exact Decimal, controlled patching, and UUID schema names.
- Lines 7–14: Import SQL text, database exception classes, the application factory, and all models used for fixtures; blank lines separate declarations.
- Lines 15–22: Declare InventoryTests and create a fresh testing app/context for each test. Retain the original engine, connect, and start an outer transaction.
- Lines 23–28: Generate an internally controlled schema name, create it, set a transaction-local search path, and create all four tables. Bind the app engine slot to this connection and configure ORM commits to release savepoints while leaving the outer transaction uncommitted.
- Lines 29–34: Create a category fixture, commit its savepoint, retain its generated ID, construct the Flask client, and prepare the exact five-field valid request payload.
- Lines 35–43: Remove the session, restore default transaction joining and the app engine, roll back the outer transaction (including test schema/tables), close/dispose connections, and pop the context. No existing application table is dropped.
- Lines 44–53: POST a valid item; assert HTTP 201, two-decimal serialization, category name, and unsold status. Remove the session and reload the Item from PostgreSQL to check exact Decimal storage.
- Lines 54–61: PUT a complete edited item, check HTTP 200 and its name, remove cached session data, GET the list, and check updated price and ISO date.
- Lines 62–67: DELETE the item, require HTTP 204 and an empty response, remove the session, and check the row is absent and the list empty.
- Lines 68–79: Insert a second category through the ORM, require it to appear sorted in the lookup response, then change a created item to that category and assert the returned related name. This verifies the lookup reads the database.
- Lines 80–86: Build invalid cases for non-object JSON, missing/extra fields, wrong/blank/oversized text, invalid IDs, booleans, negative/nonfinite/overprecise/oversized prices, and bad dates.
- Lines 87–96: Send each bad payload explicitly as JSON (including null), require HTTP 400 and an error field, verify no records were written, and separately check malformed JSON and a wrong content type (415).
- Lines 97–107: Attempt a negative-price update and confirm the stored price is unchanged. Require JSON 404 errors for missing IDs and 404 for an unknown endpoint.
- Lines 108–114: Check zero and the maximum accepted price, trimming of surrounding whitespace, and consistently two-decimal responses.
- Lines 115–125: Create an item and a platform/sale fixture, check its derived sold status, then require DELETE to return 409 and retain the item. No sales-management API is added by this fixture.
- Lines 126–134: Inject constraint and operational commit failures, expect safe 409/503 responses without private details, check rollback left no items, and prove the session can accept a subsequent valid request.
- Lines 135–138: Separate the executable guard and run unittest.main when this file is executed directly.

## frontend/tests/inventory.browser.cjs

Optional Playwright test-only script, run from the workspace root with NODE_PATH pointing at temporary tooling. It opens installed Chrome against Vite and uses the real Flask/PostgreSQL backend for CRUD.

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
 30 |     await page.goto(base)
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
- Lines 29–35: Navigate to Vite, wait for Add, request categories through the real proxy, and assert a successful nonempty lookup response.
- Lines 36–43: Open the actual form; compare its option names with database API output. Fill name, category ID, price, date, and condition through accessible labels.
- Lines 44–51: Register a POST response listener before clicking Submit to avoid a race, require HTTP 201, retain the created ID, wait for success and its Edit button, then independently verify persisted name and price.
- Lines 52–60: Reload the page, open Edit through its accessible button name, check the loaded price, change name/price, save, wait for the new row, and confirm the updated values from PostgreSQL.
- Lines 61–71: Reload again, cancel the first deletion and confirm the row remains, accept a second deletion, wait for confirmation and row removal, verify database absence, and clear the cleanup ID.
- Lines 72–79: Switch to a 390-pixel viewport and assert no document-level horizontal overflow. Deliberately mock only the list endpoint to return JSON 503, verify the displayed alert, remove the mock, and refresh to verify recovery.
- Lines 80–85: Require no browser page errors and print the passing-workflow summary. In finally, attempt to delete only this test’s item if it remains and close Chrome.
- Lines 86–88: Close main; report unexpected failures and set a nonzero process exit code so the test command accurately fails.

## frontend/src/index.css

Global plain CSS imported by unchanged main.jsx. Selectors correspond to classes and semantic elements in App, Inventory, ItemForm, and ItemTable. Each line is one complete rule; no styling dependency was added.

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
```

- Lines 1–1: Use a system-font fallback stack, green-gray text/background, and readable rendering; Inter is used only if already available.
- Lines 2–2: Include padding and borders in all element widths to simplify responsive sizing.
- Lines 3–3: Remove the browser’s default body margin.
- Lines 4–4: Make form controls inherit the application font.
- Lines 5–5: Give controls consistent borders, rounded corners, and padding.
- Lines 6–6: Make enabled buttons look clickable with a white surface, green text, and emphasized labels.
- Lines 7–7: Change only enabled button backgrounds on hover.
- Lines 8–8: Dim disabled buttons and show their unavailable pointer state.
- Lines 9–9: Provide a visible three-pixel keyboard-focus ring with offset.
- Lines 10–10: Let links inherit surrounding text color.
- Lines 11–11: Remove default heading/paragraph margins so layout rules control spacing.
- Lines 12–12: Scale the main heading within 28–38 pixels, tighten tracking, and add vertical spacing.
- Lines 13–13: Size secondary headings at 18 pixels with slightly tighter tracking.
- Lines 14–14: Create a spaced flex topbar with a white surface, minimum height, padding, and bottom divider.
- Lines 15–15: Lay out the brand as an inline flex link with a bold, tightly spaced wordmark.
- Lines 16–16: Center the decorative V inside a green rounded square with white text.
- Lines 17–17: Color and position the wordmark dot.
- Lines 18–18: Use smaller muted supporting text with comfortable line height.
- Lines 19–19: Use a two-column desktop workspace; minmax(0,1fr) lets content shrink without widening the document.
- Lines 20–20: Give the sidebar spacing, a subtle surface, and a right divider.
- Lines 21–21: Style navigation labels/eyebrow text with small uppercase-style tracking and weight.
- Lines 22–22: Separate navigation from its section label.
- Lines 23–23: Style the active navigation link as a padded green-tinted flex row without underlining.
- Lines 24–24: Position the sidebar note with subdued small text and readable line height.
- Lines 25–25: Constrain and center main content; responsive padding and min-width:0 allow tables to scroll inside their container.
- Lines 26–26: Align the page heading and Add button with a flex row, gap, and bottom spacing.
- Lines 27–27: Use green primary buttons with white text and prevent their labels wrapping.
- Lines 28–28: Darken enabled primary buttons on hover.
- Lines 29–29: Give panels white surfaces, borders, rounded corners, clipping, spacing, and a subtle shadow.
- Lines 30–30: Lay out panel title/actions with a divider, padding, and flexible spacing.
- Lines 31–31: Style the item count as a small muted pill aligned with its heading.
- Lines 32–32: Allow the table container to scroll horizontally when columns exceed the available width.
- Lines 33–33: Make the table full width with collapsed borders, small text, and left alignment.
- Lines 34–34: Distinguish headers with subtle background, compact uppercase-sized text, spacing, and no wrapping.
- Lines 35–35: Pad cells and separate rows with thin borders.
- Lines 36–36: Highlight hovered table rows subtly.
- Lines 37–37: Put condition text below the item name in smaller muted type.
- Lines 38–38: Use tabular numerals for aligned prices and keep currency on one line.
- Lines 39–39: Give status badges small padded rounded shapes and emphasized text.
- Lines 40–40: Use amber tones for unsold status.
- Lines 41–41: Use green tones for sold status; visible text also conveys the state.
- Lines 42–42: Lay out row actions side by side with a small gap.
- Lines 43–43: Keep row buttons smaller than page-level controls.
- Lines 44–44: Color destructive-action labels red.
- Lines 45–45: Center empty/loading messages with generous padding and readable muted text.
- Lines 46–46: Give empty-state headings stronger text color and spacing.
- Lines 47–47: Pad the add/edit form panel.
- Lines 48–48: Separate the form controls from their explanatory heading.
- Lines 49–49: Remove default fieldset border/spacing and allow it to shrink inside the grid.
- Lines 50–50: Use two equal shrinkable columns with 20-pixel gaps for desktop form fields.
- Lines 51–51: Stack each explicit label above its control with an eight-pixel gap.
- Lines 52–52: Use compact emphasized text for labels.
- Lines 53–53: Make inputs/selects fill their grid cells without forcing overflow and use readable surface/text colors.
- Lines 54–54: Lay out form actions in a row with spacing above and between buttons.
- Lines 55–55: Give notices consistent padding, radius, spacing, font size, and line height.
- Lines 56–56: Use pale red surfaces/borders and dark red text for errors.
- Lines 57–57: Use pale green surfaces/borders and dark green text for success.
- Lines 58–58: Style the footer with a divider, white surface, padding, and small muted text.
- Lines 59–59: Visually hide the table caption while keeping it available to screen readers; clip its one-pixel box without display:none.
- Lines 60–60: At 900px or narrower, switch to one content column, turn the sidebar into a compact top navigation strip, hide secondary sidebar text/tagline, and reduce top content spacing.
- Lines 61–61: At 560px or narrower, reduce header/footer padding, stack page heading/actions and form fields, and tighten panel-heading spacing.

## Design reasoning and alternatives

The existing React/Vite setup is reused rather than rebuilt. One page owns data
and mutation state; a form and table receive explicit props. This is enough for
Phase 2 without a router, state library, UI library, or TypeScript. Fetch remains
the browser networking interface. A Vite development proxy avoids cross-origin
requests; Flask-CORS is an alternative when browser/API origins must differ.

A Flask Blueprint separates HTTP inventory behavior from app initialization.
Validation is close to the routes because only one writable resource exists so
far. A schema-validation library is an alternative for larger APIs; here it
would add a dependency without reducing much complexity.

PUT requires all five editable fields. PATCH would suit partial updates, but it
is not required. Unknown fields are rejected so clients cannot set IDs or status.
Validation runs before mutation. The database foreign keys/checks remain the
final protection against invalid or concurrent writes. Constraint failures roll
back the session and return safe conflict JSON; they never reveal SQL parameters.

Amounts are parsed as Decimal, bounded to NUMERIC(10,2), and accepted only at cent
precision. Responses are strings such as "100.10"; frontend formatting is for
display only. Silently accepting three decimal places could let PostgreSQL round
an amount differently from the user's intended purchase price. Dates must be
both correctly formatted and real calendar dates.

Eager-loading the category and zero-or-one sale avoids one extra query per row
when serializing an inventory list. The existing unique sales.item_id prevents
join duplication. No sold flag, category name, or profit total is stored on Item.
Deleting a sold item is rejected in the API and by PostgreSQL RESTRICT, preserving
financial history. There is no sales-management endpoint or sale form yet.

After a successful write, React refetches authoritative server data rather than
editing its arrays optimistically. If a write succeeds but its refresh fails,
the UI preserves the success notice and explains how to reload without creating
a duplicate. Initial Fetch requests are canceled during effect cleanup, including
React StrictMode's development remount. Input values use controlled state; the
ItemForm key remounts that state when switching between distinct items/add mode.

## Actual create/update/delete data flow

1. main.jsx mounts App, which renders Inventory.
2. Inventory's effect calls fetchInventory → api.js → relative /api/items and
   /api/categories → Vite proxy → registered Flask blueprint → SQLAlchemy SELECTs
   → PostgreSQL → JSON arrays → state setters → ItemTable and dynamic options.
3. Add/Edit opens ItemForm. Its useState holds all five editable fields.
   change updates the field named by the input; submit prevents navigation and
   passes a numeric category ID plus string price/date/text values to save.
4. save → mutate → api → POST /api/items or PUT /api/items/<id>. Flask parses
   JSON, validate_item normalizes/validates it and verifies the category foreign
   key. Item construction or setattr changes the ORM object; commit flushes the
   INSERT/UPDATE and commits PostgreSQL's transaction.
5. serialize_item traverses category and sale, emits a decimal string and ISO
   date, and returns JSON. mutate closes the form, announces success, then
   refresh fetches authoritative rows and categories for the updated table.
6. Delete calls remove; cancel does nothing, confirm calls DELETE. find_item
   checks the primary key and the sale relationship. An unsold row is deleted
   and committed; a sold row returns 409. api handles 204 without JSON parsing,
   and mutate refreshes the table after success.

## Database operations and equivalent SQL

The schema is unchanged: items.category_id references categories.id;
sales.item_id uniquely references items.id. No Phase 2 schema migration is needed.
Reads do not commit; Flask-SQLAlchemy removes request sessions at teardown.
Writes explicitly commit; database errors explicitly roll back before returning.

Simplified equivalents (values are bound parameters, not string concatenation):

```sql
SELECT id, name FROM categories ORDER BY name;
SELECT * FROM categories WHERE id = :category_id;
SELECT items.*, categories.*, sales.*
FROM items
LEFT JOIN categories ON items.category_id = categories.id
LEFT JOIN sales ON sales.item_id = items.id
ORDER BY items.id DESC;
INSERT INTO items (name, category_id, purchase_price, purchase_date, condition)
VALUES (:name, :category_id, :purchase_price, :purchase_date, :condition);
UPDATE items SET name = :name, category_id = :category_id,
  purchase_price = :purchase_price, purchase_date = :purchase_date,
  condition = :condition WHERE id = :id;
DELETE FROM items WHERE id = :id;
COMMIT;
```

ORM get uses the primary-key identity map when available and SELECT otherwise.
Relationship access can issue a SELECT when not already loaded. joinedload
populates category/sale with the list query. commit flushes pending writes and
expires attributes; subsequent serialization can reload committed state. A failed
commit requires rollback before the session can serve another request.

## Test evidence and boundaries

Executed from the workspace root:

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -v
```

Final result: 13 tests passed (6 Phase 1 + 7 Phase 2). The invalid-request test
contains additional subtests. Tests use real PostgreSQL schemas, not SQLite.
Initial fixture failure: json=None sent no JSON content type (415); the test was
corrected to encode an explicit null body to check the intended 400 response.

Executed from frontend:

```sh
npm run build
npm run lint
```

Final result: Vite build passed; Oxlint passed without warnings. An initial effect
lint warning was resolved by making mount-time asynchronous loading explicit.

Executed with Flask and Vite running:

```sh
env NODE_PATH=/private/tmp/vendalyt-qa/node_modules node frontend/tests/inventory.browser.cjs
```

Final result: PASS for dynamic categories, real browser CRUD, reload persistence,
independent PostgreSQL reads, canceled/confirmed deletion, 390px document overflow,
error/retry handling, and zero browser page errors. The browser test's first run
exposed an unclear category label, which was fixed with a separate associated
label. A subsequent test selector matched both an item cell and its action cell;
it was narrowed to the unique Edit button before the final passing run.

The browser test uses real backend/database operations for CRUD and a mocked
503 only for deliberate error-state testing. It does not claim all browsers or
all edge cases were tested. The static build alone is not the browser evidence.
Test schemas are rolled back; browser-created items are deleted by the test.
Existing sample/user inventory is not reset.

## Integration review and phase boundary

- React ↔ Fetch ↔ Vite proxy ↔ Flask: verified by actual Chrome CRUD requests.
- Flask ↔ SQLAlchemy ↔ PostgreSQL: verified by route/foundation suites and fresh
  Python connections checking browser-created, updated, and deleted rows.
- API fields ↔ React: verified dynamic category IDs/names, full request fields,
  two-decimal price strings, ISO dates, derived status, and success/error handling.
- Phase 1 health, schema constraints, fee-history behavior, and relationships:
  all original tests rerun and passed.
- Sales CRUD and platform lookup: not applicable yet (Phase 3).
- Dashboard/profit reports: not applicable yet (Phase 4).

## Non-source documentation and archive files

README.md now explains both implemented phases, the archive location, server
startup, the complete inventory API contract, validation/status codes, optional
test-only Playwright installation, exact test commands, manual workflows, and
production-proxy limitations. Its existing PostgreSQL setup instructions remain.

archive/stage-1/README.md explains that the archive is unchanged source rather
than an independent installation and records original/destination paths and
verified SHA-256 values for all 11 moved files. The originals contain no new
Phase 2 code; inspect them in the archive if reviewing Stage 1.

This document is the complete Phase 2 source walkthrough and is not imported by
the application. docs/phase-1-walkthrough.md remains the historical Phase 1
snapshot, so its old app.py line numbers intentionally describe that phase.

## Run and rubric coverage

Follow README.md for PostgreSQL startup, Flask port 5001, and Vite port 5173.
Open http://127.0.0.1:5173, add an item, reload, edit it, reload, cancel deletion,
then confirm deletion. Query GET /api/items or inspect PostgreSQL to compare.

Phase 2 demonstrates persisted inventory create/read/update/delete and a
PostgreSQL-populated category dropdown. Schema design remains covered by Phase 1.
The full 25-point mutation requirement still needs sales CRUD in Phase 3;
filter/report points await Phase 4. No complete Stage 2 readiness claim is made.

Phase 2 is complete. Phase 3 requires explicit approval before implementation.
