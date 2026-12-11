# Stage 3 — Phase 1: SQL Injection Protection

This is the CS348 **Stage 3 Phase 1** report. It is separate from the older five
Stage 2 development walkthroughs. Phase 2 (indexes) has not begun.

## 1. Existing functionality

The application already used SQLAlchemy model objects and expressions for
inventory/sales CRUD and lookup/report queries. Inventory names and conditions
are validated as nonblank, length-limited strings without banning apostrophes.
IDs, prices, shipping, and dates are validated before use. Reports accept only
platform_id, category_id, start_date, and end_date; their actual SQL columns and
ORDER BY expressions are chosen by source code, not by client-supplied names.

The Phase 0 audit found no user-controlled SQL string concatenation in production
routes. Fixed SQL text exists for connectivity checks. Test fixture schema-name
f-strings use internally generated UUIDs, not HTTP input. Error-message and URL
f-strings are not SQL statements.

Psycopg already has prepare_threshold=5 in the audited environment. After repeated
execution on one connection, it creates named server-prepared statements. This
phase verifies that behavior rather than changing the configuration or adding
redundant production queries.

## 2. Changes made

Added five PostgreSQL security regression tests and this explanation. No Flask
route, frontend component, model, configuration, dependency, or existing test was
changed. No indexes, stored procedures, or new API endpoints were added.

## 3. Files changed

- backend/tests/test_stage3_security.py: the complete new security suite.
- docs/stage3-phase1-security.md: this source walkthrough, course mapping,
  verification report, and demonstration guide. It is documentation, not code
  imported or executed by the application.

The existing course_materials directory was already untracked at the start; it
was not created or changed by this phase. STAGE3_NOTES.md is reserved for Phase 4.

## 4. Line-by-line explanation

### File overview: backend/tests/test_stage3_security.py

The file is discovered by Python unittest. It imports the existing Phase 2 test
fixture, which creates a random schema in a PostgreSQL transaction, binds Flask’s
session to that connection, and turns session commits into savepoint releases.
Tests therefore exercise the real endpoints and database without committing
records into public tables. Fixture rollback undoes the temporary schema, its
tables, and its rows. This is testing isolation, not the future two-session
concurrency demonstration.

The full final contents follow. Line numbers refer to the actual Python file.
Blank lines separate imports/functions; they have no runtime effect.

```text
  1 | import unittest
  2 | from decimal import Decimal
  3 |
  4 | from sqlalchemy import event, text
  5 |
  6 | import test_items
  7 | from backend.models import Category, Item, Platform, db
  8 |
  9 |
 10 | class SecurityTests(unittest.TestCase):
 11 |     setUp = test_items.InventoryTests.setUp
 12 |     tearDown = test_items.InventoryTests.tearDown
 13 |
 14 |     def sale_payload(self):
 15 |         item = self.client.post('/api/items', json=self.payload | {'purchase_price': '100.00'}).json
 16 |         platform = Platform(name='Security platform', fee_percentage=Decimal('10.00'))
 17 |         db.session.add(platform)
 18 |         db.session.commit()
 19 |         return dict(item_id=item['id'], platform_id=platform.id, sale_price='160.00',
 20 |                     shipping_cost='10.00', sale_date='2026-11-02')
 21 |
 22 |     def test_names_and_conditions_are_literal_strings(self):
 23 |         guard = self.client.post('/api/items', json=self.payload | {'name': 'Untouched item'}).json
 24 |         names = ("Men's Running Shoes", "X' OR 'Y' = 'Y", "X'; UPDATE items SET condition = 'changed'; --")
 25 |         for name in names:
 26 |             with self.subTest(name=name):
 27 |                 response = self.client.post('/api/items', json=self.payload | {'name': name, 'condition': name})
 28 |                 self.assertEqual(response.status_code, 201)
 29 |                 item_id = response.json['id']
 30 |                 self.assertEqual(response.json['name'], name)
 31 |                 matches = db.session.scalars(db.select(Item).filter_by(name=name)).all()
 32 |                 self.assertEqual([item.id for item in matches], [item_id])
 33 |                 response = self.client.put(f'/api/items/{item_id}', json=self.payload | {'name': name + ' updated', 'condition': name})
 34 |                 self.assertEqual(response.status_code, 200)
 35 |                 db.session.expire_all()
 36 |                 self.assertEqual(db.session.get(Item, item_id).name, name + ' updated')
 37 |                 self.assertEqual(db.session.get(Item, item_id).condition, name)
 38 |         listed = self.client.get('/api/items').json
 39 |         self.assertEqual(len(listed), 4)
 40 |         self.assertEqual(next(item for item in listed if item['id'] == guard['id']), guard)
 41 |
 42 |     def test_driver_receives_sql_and_values_separately(self):
 43 |         captured = []
 44 |         payload = "X' OR 'Y' = 'Y"
 45 |
 46 |         def capture(connection, cursor, statement, parameters, context, executemany):
 47 |             if statement.startswith(('INSERT INTO items', 'UPDATE items')):
 48 |                 captured.append((statement, dict(parameters)))
 49 |
 50 |         event.listen(self.connection, 'before_cursor_execute', capture)
 51 |         try:
 52 |             created = self.client.post('/api/items', json=self.payload | {'name': payload})
 53 |             self.assertEqual(created.status_code, 201)
 54 |             response = self.client.put(f'/api/items/{created.json["id"]}', json=self.payload | {'name': payload + ' updated'})
 55 |             self.assertEqual(response.status_code, 200)
 56 |         finally:
 57 |             event.remove(self.connection, 'before_cursor_execute', capture)
 58 |         self.assertEqual(len(captured), 2)
 59 |         for (statement, parameters), expected in zip(captured, (payload, payload + ' updated')):
 60 |             self.assertNotIn(expected, statement)
 61 |             self.assertIn('%(name)s', statement)
 62 |             self.assertEqual(parameters['name'], expected)
 63 |
 64 |     def test_invalid_typed_fields_do_not_modify_inventory_or_sales(self):
 65 |         body = self.sale_payload()
 66 |         before = self.client.get('/api/items').json
 67 |         attack = "1 OR 1=1; --"
 68 |         for field in ('category_id', 'purchase_price', 'purchase_date'):
 69 |             with self.subTest(resource='items', field=field):
 70 |                 response = self.client.post('/api/items', json=self.payload | {field: attack})
 71 |                 self.assertEqual(response.status_code, 400)
 72 |                 self.assertIn('error', response.json)
 73 |         for field in ('item_id', 'platform_id', 'sale_price', 'shipping_cost', 'sale_date'):
 74 |             with self.subTest(resource='sales', field=field):
 75 |                 response = self.client.post('/api/sales', json=body | {field: attack})
 76 |                 self.assertEqual(response.status_code, 400)
 77 |                 self.assertIn('error', response.json)
 78 |         self.assertEqual(self.client.get('/api/items').json, before)
 79 |         self.assertEqual(self.client.get('/api/sales').json, [])
 80 |         self.assertEqual(self.client.post('/api/sales', json=body).status_code, 201)
 81 |
 82 |     def test_report_filters_cannot_bypass_selection_or_choose_identifiers(self):
 83 |         body = self.sale_payload()
 84 |         self.assertEqual(self.client.post('/api/sales', json=body).status_code, 201)
 85 |         other_category = Category(name='Other security category')
 86 |         db.session.add(other_category)
 87 |         db.session.commit()
 88 |         other = self.client.post('/api/items', json=self.payload | {'name': 'Other item', 'category_id': other_category.id}).json
 89 |         self.assertEqual(self.client.post('/api/sales', json=body | {'item_id': other['id']}).status_code, 201)
 90 |         baseline = self.client.get('/api/reports/profit', query_string={'category_id': self.category_id}).json
 91 |         self.assertEqual([sale['item_id'] for sale in baseline['sales']], [body['item_id']])
 92 |         self.assertEqual(baseline['totals']['net_profit'], '34.00')
 93 |         attack = "1 OR 1=1; --"
 94 |         cases = [{field: attack} for field in ('category_id', 'platform_id', 'start_date', 'end_date')]
 95 |         cases += [{'order_by': 'sale_price; DELETE FROM sales; --'}, {'category_id': [self.category_id, attack]}]
 96 |         for parameters in cases:
 97 |             with self.subTest(parameters=parameters):
 98 |                 response = self.client.get('/api/reports/profit', query_string=parameters)
 99 |                 self.assertEqual(response.status_code, 400)
100 |                 self.assertIn('error', response.json)
101 |         self.assertEqual(len(self.client.get('/api/sales').json), 2)
102 |         self.assertEqual(self.client.get('/api/reports/profit', query_string={'category_id': self.category_id}).json, baseline)
103 |
104 |     def test_existing_driver_prepares_parameterized_orm_query(self):
105 |         literal_name = "X' OR 'Y' = 'Y"
106 |         category = Category(name=literal_name)
107 |         db.session.add(category)
108 |         db.session.commit()
109 |         expected_id = category.id
110 |         threshold = self.connection.connection.driver_connection.prepare_threshold
111 |         self.assertIsInstance(threshold, int, 'Server preparation must be enabled for this course demonstration.')
112 |         query = db.select(Category).filter_by(name=literal_name)
113 |         for _ in range(threshold + 1):
114 |             matches = db.session.scalars(query).all()
115 |             self.assertEqual([row.id for row in matches], [expected_id])
116 |         rows = db.session.execute(text('SELECT name, statement, parameter_types FROM pg_prepared_statements')).mappings().all()
117 |         prepared = [row for row in rows if 'FROM categories' in row['statement'] and 'categories.name = $1' in row['statement']]
118 |         self.assertTrue(prepared, 'Expected a real PostgreSQL server-prepared lookup, not merely a compiled ORM expression.')
119 |         for row in prepared:
120 |             self.assertTrue(row['name'])
121 |             self.assertNotIn(literal_name, row['statement'])
122 |             self.assertEqual(list(row['parameter_types']), ['character varying'])
```

- **Lines 1–2:** Import Python’s built-in unittest framework and Decimal. Decimal makes the test platform’s fee exact; no testing dependency is installed.
- **Lines 3–7:** Blank lines separate imports. SQLAlchemy event observes executions and text wraps a fixed catalog query. Import test_items as a module to reuse its fixture without accidentally discovering its test class again. Import the real Category, Item, Platform, and shared db objects.
- **Lines 8–12:** Separate the test class and declare SecurityTests as a unittest.TestCase. Alias the existing setUp and tearDown methods: they create a fresh app, temporary PostgreSQL schema, connection-bound session, and outer transaction; teardown rolls everything back.
- **Lines 13–16:** Separate and define sale_payload(self), which prepares valid fixture data. POST through the real inventory route, copying the standard payload while setting purchase price to 100.00. Decode its JSON and construct a test-only platform with an exact 10% default.
- **Lines 17–20:** Add the platform and commit the ORM session’s savepoint to make its generated ID available inside this test. Return the exact five editable sale fields: item/platform IDs, 160.00 sale price, 10.00 shipping, and an ISO sale date. The outer transaction is never committed to public application tables.
- **Lines 21–24:** Declare the literal-text test and create an unrelated guard item through the API. Test a legitimate apostrophe, the lecture’s OR payload, and an UPDATE-shaped string. These are Python strings submitted as data, not executable SQL statements.
- **Lines 25–28:** Loop through all three strings. subTest labels failures without abandoning other cases. POST each string as both name and condition using the full valid item payload, and require HTTP 201.
- **Lines 29–32:** Read the returned primary key and require the exact unmodified name. Run an ORM equality lookup with name passed as a bound value; scalars returns Item objects and all collects them. Compare the returned IDs with the one created ID, proving the OR-looking name does not broaden the lookup.
- **Lines 33–37:** PUT a complete editable representation to the numeric item URL, appending updated to its name and preserving the literal condition. Require HTTP 200. expire_all invalidates cached attributes, so get reloads the stored row. Assert exact name and condition values from PostgreSQL.
- **Lines 38–40:** Fetch the inventory list; require exactly the guard plus three created items. next selects the guard by primary key from a generator expression, and whole-dictionary equality requires its values/status to remain unchanged. This catches unintended modification of unrelated fixture rows.
- **Lines 41–44:** Declare the SQL/parameter-separation test, initialize its captured-execution list, and select the lecture-shaped payload.
- **Lines 45–48:** Define the execution observer. Its six arguments are the SQLAlchemy connection, driver cursor, SQL statement string, parameter values, execution context, and executemany flag. Only item INSERT/UPDATE executions are recorded. Copy their parameter dictionary so assertions inspect the actual values handed to the driver.
- **Lines 49–53:** Attach the observer to this isolated connection’s before_cursor_execute event, then POST the injection-looking name through Flask and require success. The observer only records; it does not alter or execute extra SQL.
- **Lines 54–57:** Update the created item with the same payload plus an ordinary suffix and require success. finally removes the observer even if an assertion fails, preventing instrumentation leaking into later tests.
- **Lines 58–62:** Require exactly two captured writes. zip pairs them with the expected create/update names; tuple unpacking assigns statement, parameters, and expected. Assert the complete input is absent from SQL text, that a Psycopg name placeholder is present, and that the input is exactly the separate name parameter.
- **Lines 63–67:** Declare the typed-input rejection test. Create a valid item/platform request template, save a baseline inventory response, and define a string that is invalid as an ID, amount, or date.
- **Lines 68–72:** For category_id, purchase_price, and purchase_date, copy a valid item body and replace one field with the attack. Each labeled subtest must receive HTTP 400 with an error JSON field.
- **Lines 73–77:** Repeat through sale item/platform IDs, sale price, shipping cost, and sale date. Each malformed typed value must produce the existing safe validation response, not a database write.
- **Lines 78–80:** Require the original inventory representation unchanged and no sales inserted. Submit the valid sale afterward and require HTTP 201, proving rejected inputs do not leave subsequent valid requests unusable.
- **Lines 81–87:** Declare report-filter protection. Create a valid sale through the actual endpoint. Add a second category and commit its fixture savepoint so its ID can support an unrelated second sale.
- **Lines 88–92:** Create another item in the second category and record its sale. Query the report for the original category and require only the original item and 34.00 net profit. Two categories make filter-bypass checks meaningful rather than testing a one-row database.
- **Lines 93–95:** Build attack cases for each supported filter. Also attempt an unsupported order_by SQL fragment and a repeated category parameter whose list is encoded as multiple values. These exercise the existing allowed-parameter whitelist, not a new sorting feature.
- **Lines 96–100:** Send every case to the real profitability endpoint using query_string encoding, label it with subTest, and require JSON HTTP 400. No payload is interpolated into SQL by the test.
- **Lines 101–102:** Require both legitimate sales still exist and require the valid category-filtered report, including all rows/totals, to equal its earlier baseline.
- **Lines 103–109:** Declare prepared-statement verification. Add a test-only category whose literal name is the OR payload, commit its savepoint, and retain its primary key. Another ordinary category already exists from the shared fixture, so broadened equality would return an incorrect ID set.
- **Lines 110–112:** Read the existing driver preparation setting without changing it: self.connection is SQLAlchemy’s Connection, its connection is the pooled DBAPI proxy, and driver_connection is the actual Psycopg connection. Require an integer threshold; disabled preparation should fail this demonstration clearly. Build the same filter_by(name=...) expression pattern already used in seed.py.
- **Lines 113–115:** Execute the lookup threshold+1 times on the same connection (six with the observed default of five). Each result must contain only the intended category ID. The underscore is an unused loop counter. No literal_binds compilation or manual SQL quoting is used.
- **Lines 116–118:** Execute a fixed SELECT against pg_prepared_statements on that same connection. mappings exposes dictionary-like rows. Select prepared SQL entries for the actual category-name lookup containing PostgreSQL’s $1 placeholder; require at least one real server entry instead of merely trusting an ORM expression or driver setting.
- **Lines 119–122:** For each matching server entry, require a nonempty prepared name, absence of the literal attack in the stored SQL, and the expected character-varying parameter type. This distinguishes actual server preparation from ordinary parameter binding and does not hardcode generated names such as _pg3_0.

### Why these choices

In the new tests, `self.payload | {field: value}` is Python dictionary union:
it creates a new request dictionary, with right-hand fields replacing any
matching keys. It does not change the shared fixture’s original dictionary.
List comprehensions such as `[item.id for item in matches]` collect a specific
attribute from each returned object so assertions compare exact ID sets/lists.


Preserving existing ORM queries is simpler than replacing them with raw SQL.
Testing at the Flask route boundary verifies validation, serialization, and
PostgreSQL behavior together. Observing driver parameters avoids falsely claiming
that merely accepting a quote proves the query was parameterized. Reading the
server catalog avoids equating an ORM client-side SQL cache with an actual
server-prepared statement. Reusing the existing fixture avoids a new test
framework or destructive database reset.

The extra ORM equality probes are test-only checks. They do not add an inventory
search endpoint. Likewise the catalog SELECT is verification code, not an extra
production query. Existing server preparation is automatic, connection-local,
and threshold-based; it is not forced from the first request or implemented using
SQL PREPARE/EXECUTE commands in the application.

## 5. Course concept mapping

Slide numbers are one-based PDF pages, matching printed numbers where shown.
All cited lecture files were reviewed in Phase 0; the SQL in Code screenshot
examples were also inspected visually where text extraction omitted their code.

| Implementation/evidence | Lecture | Slides | Concept | Classification |
| --- | --- | --- | --- | --- |
| Existing Item/Sale object CRUD, exercised by these tests | SQLInCode_slides (1).pdf | 20–27 | Classes map to tables; objects to rows; ORM queries | APPLICATION OF COURSE CONCEPT |
| Driver SQL/parameter separation; valid apostrophes and literal payloads | SQLInCode_slides (1).pdf | 16, 29 | Pass input separately; SQL injection protection | APPLICATION OF COURSE CONCEPT |
| Actual server-prepared lookup plus ORM | SQLInCode_slides (1).pdf | 8–11, 29–30 | Prepare/execute and use at least two access techniques | APPLICATION OF COURSE CONCEPT |
| Existing ID/type/date/amount validation and allowed report fields | RelationalModel_slides (1).pdf; SQLInCode_slides (1).pdf | 31; 29 | Attribute domains; validate inputs | APPLICATION OF COURSE CONCEPT |
| Event listener exposing the driver’s SQL/parameters | SQLInCode_slides (1).pdf | 16, 29 | Verification of separate parameters | NECESSARY EXTENSION |
| pg_prepared_statements and driver threshold inspection | SQLInCode_slides (1).pdf | 11, 29–30 | Verification of real prepared statements | NECESSARY EXTENSION |
| Reused temporary schemas/savepoints and unittest subtests | TransactionsConcurrency_slides (2).pdf | 9–11 | Rollback supports safe, isolated verification | NECESSARY EXTENSION |

The last three mechanisms are verification tools, not claims that the exact
Python callbacks/catalog view/savepoint syntax appeared in lecture. No optional
extension is implemented.

### Necessary extensions explained from scratch

**SQLAlchemy execution event:** a callback runs immediately before the driver
executes a query. It receives SQL text and its separate parameter dictionary.
Our callback records only the two relevant writes and is always removed. This
is a short test-only way to prove the principle shown on SQL in Code slide 16.
Without it, a test could show correct output without directly checking parameter
separation.

**PostgreSQL prepared-statement catalog:** pg_prepared_statements lists prepared
statements belonging to the current connection. We inspect it on the same
connection that executed the repeated ORM query. A different psql connection
will not show another application connection’s prepared statements. The stored
SQL uses $1 rather than containing the user string. Psycopg prepares through the
PostgreSQL protocol; automatic server preparation is not identical to ordinary
parameter binding, and it is not the same thing as an application SQL string
containing PREPARE.

**Existing rollback fixture:** an outer transaction creates a temporary schema;
Flask’s session commits release nested savepoints rather than committing that
outer transaction. Teardown rolls back the entire test schema. This supports
safe database verification without deleting existing application data. It does
not prove cross-connection durability or simultaneous transactions; those are
separate later demonstrations.

References for PostgreSQL-specific mechanics (supporting the primary lectures):
- https://www.psycopg.org/psycopg3/docs/advanced/prepare.html
- https://www.postgresql.org/docs/17/view-pg-prepared-statements.html
- https://docs.sqlalchemy.org/en/21/core/events.html#sqlalchemy.events.ConnectionEvents.before_cursor_execute

## 6. Equivalent SQL

These are simplified conceptual equivalents, not captured full ORM SQL:

```sql
INSERT INTO items (name, category_id, purchase_price, purchase_date, condition)
VALUES (:name, :category_id, :price, :purchase_date, :condition);

UPDATE items
SET name = :name, condition = :condition
WHERE id = :item_id;

SELECT * FROM items WHERE name = :name;

SELECT sales.*
FROM sales JOIN items ON items.id = sales.item_id
WHERE items.category_id = :category_id
  AND sales.platform_id = :platform_id
  AND sales.sale_date >= :start_date
  AND sales.sale_date <= :end_date;
```

SELECT chooses values; FROM identifies the relation; WHERE restricts rows; JOIN
links each sale to its item using the foreign key. Optional report predicates
are included only when supplied. The column expressions remain fixed; values
are bound separately. The existing sales.item_id unique index can support the
join; new filter indexes are not part of this phase.

Actual driver SQL checked by the event test contains `%(name)s`, with the string
stored separately in parameters['name']. The test fails if that complete input
appears in the statement itself.

The server-preparation test requires the actual server SQL to contain this shape:

```sql
SELECT categories.id, categories.name
FROM categories
WHERE categories.name = $1::VARCHAR
```

The fixed catalog query executed by the test is:

```sql
SELECT name, statement, parameter_types
FROM pg_prepared_statements;
```

The `%(... )s` driver notation, conceptual `:name`, and PostgreSQL `$1` notation
are different layers of parameter representation. None means string-format the
user value into SQL. The test checks actual parameter separation and an actual
named server entry rather than treating them as interchangeable concepts.

Ordinary production writes explicitly COMMIT after successful validation. Database
exceptions reach app.py, which ROLLBACKs and returns safe JSON. In these tests,
the fixture wraps those session operations in savepoints inside its outer
uncommitted transaction.

## 7. Integration walkthrough

### Literal names and conditions

ItemForm state → Inventory.mutate → api.js Fetch → POST/PUT /api/items →
validate_item (length/type/whitespace checks) → Item/attribute assignment →
SQLAlchemy bound parameters → Psycopg → PostgreSQL → serialize_item → JSON →
React refresh/table. Tests enter this same flow at the Flask request boundary.

The code does not remove apostrophes or ban SQL keywords from legitimate names.
Input validation checks business-domain validity. Bound parameters keep accepted
strings from becoming SQL syntax. Validation is not a replacement for binding.

### Report filters and identifiers

ReportFilters state → Analytics URLSearchParams → GET /api/reports/profit →
report_conditions whitelist/type/date checks → fixed ORM column expressions and
bound values → PostgreSQL joins/aggregates → JSON rows/totals → React metrics.
Malformed filter input and unsupported order_by are rejected. No new sorting
endpoint is introduced. The existing grouped_profit model/column arguments are
selected by application source, not supplied by the user.

### Prepared-statement evidence

Existing seed.py-style ORM category lookup → same physical connection → repeated
executions past the current driver threshold → Psycopg server preparation →
same-connection catalog SELECT → assertion on a real name, $1 placeholder,
parameter type, and absence of the attack literal.

## 8. Testing

From the project root, with PostgreSQL running:

```sh
env PYTHONDONTWRITEBYTECODE=1 backend/.venv/bin/python -m unittest discover -s backend/tests -p test_stage3_security.py -v
env PYTHONDONTWRITEBYTECODE=1 backend/.venv/bin/python -m unittest discover -s backend/tests -v
```

The second command was executed by a wrapper that captured public-table row
fingerprints before/after and asserted equality. The unittest subprocess ran the
exact discovery arguments shown above.

From frontend:

```sh
npm run lint
npm run build -- --outDir /private/tmp/vendalyt-stage3-phase1-build --emptyOutDir
```

| Check | Expected | Actual |
| --- | --- | --- |
| Focused security suite | Five tests pass | 5 passed, 0 failed |
| Complete existing + new suite | Thirty tests pass | 30 passed, 0 failed |
| Valid apostrophe names | Accepted and stored exactly | Passed |
| OR/UPDATE-shaped free text | Literal storage; unrelated fixture untouched | Passed |
| Driver SQL/parameter separation | Payload in parameters, absent from SQL | Passed for INSERT and UPDATE |
| Invalid typed fields | JSON 400; no unintended rows | Passed |
| Report bypass/identifier/repeated-parameter attempts | JSON 400; valid report unchanged | Passed |
| Server-prepared lookup | Real catalog entry, $1, varchar parameter | Passed |
| Frontend lint | No errors/warnings | Passed |
| Frontend production build | Build completes | Passed, Vite 8.2.2 |
| Public application data preservation | Same contents before/after | SHA-256 fingerprints matched for all four tables |

Application row counts after regression: categories=5, platforms=4, items=7,
sales=4. Their contents, not merely counts, were compared before/after.

No test failures were encountered in this phase. No new dependency was needed.
No browser interaction was rerun; this phase changes only tests/documentation.
The Flask test client exercises actual routing, validation, JSON responses,
SQLAlchemy, and PostgreSQL, not browser clicks or a Vite proxy. Frontend
compatibility was checked by lint/build and unchanged API contracts.

## 9. Professor demonstration

1. Show items.py create_item and update_item: incoming JSON is validated, then
   model construction/attribute assignment and commit perform ORM writes.
2. Show reports.py report_conditions: clients supply values; source code chooses
   allowed columns. Unknown query keys are rejected.
3. Run the focused security command above. Point to the five descriptive test
   names and the passing result.
4. Show test_names_and_conditions_are_literal_strings: Men's Running Shoes is
   valid; the OR/UPDATE-looking strings stay data and the guard item is unchanged.
5. Show test_driver_receives_sql_and_values_separately and its three assertions:
   SQL has a placeholder, parameters contain the value, the value is not SQL.
6. Show test_existing_driver_prepares_parameterized_orm_query and its server
   catalog assertions. Explain the existing threshold of five, six repeated
   executions on one connection, and why the same connection is inspected.
7. Cite SQLInCode slides 11/30 for the two-technique requirement and slide 29 for
   injection protection. We demonstrate ORM plus server-prepared statements,
   without adding a stored procedure merely to increase complexity.

Suggested explanation:

“The ORM maps my objects to rows and passes accepted inputs separately from SQL.
An apostrophe is valid data; removing it would not be a substitute for parameter
binding. The tests inspect what the driver actually receives and verify a real
prepared statement on PostgreSQL. Incorrect typed filter inputs return 400, while
SQL-looking names are stored literally without changing unrelated rows.”

## 10. Issues and limitations

These tests cover the specified input paths and payloads; they are not a claim
that every possible security property has been formally proven. The production
code already met the tested protection behavior, so no rewrite was warranted.

Prepared statements are connection-local and prepared after the existing driver
threshold. This phase does not force first-use preparation, execute SQL PREPARE
commands, or assume generated statement names are stable. The test deliberately
fails if preparation is disabled in a future configuration.

New indexes, concurrent two-session schedules, and READ COMMITTED demonstrations
remain later phases. No stronger isolation or row locking was added. Existing
Stage 2 documentation is historical; final consolidated STAGE3_NOTES.md and the
README update are reserved for Stage 3 Phase 4.

No deployment, data reset, Git commit, or push occurred. No frontend or runtime
configuration was changed.

## 11. Readiness

Stage 3 Phase 1 is complete and verified. The five new tests and all existing
regressions pass. Every line of the new source is reproduced/explained above.
Stop here and obtain explicit approval before Phase 2 (database indexes), as
required by the user's Stage 3 development instructions.
