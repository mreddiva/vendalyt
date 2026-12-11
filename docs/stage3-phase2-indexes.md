# Stage 3 — Phase 2: Database Indexes

This is the CS348 Stage 3 indexing phase, distinct from the older Stage 2
five-phase implementation walkthroughs. Phase 3 transaction/concurrency work
has not begun. These are physical access structures, not new business tables.

## 1. Existing functionality

The application already uses PostgreSQL, SQLAlchemy ORM, parameter-bound
filters, relational constraints, and commits/rollbacks. The Phase 0 audit
confirmed seven B-tree indexes automatically supporting primary-key/unique
constraints. In particular, sales_item_id_key already supports sale lookup by
item and enforces the one-sale-per-item rule; it must not be duplicated.

| Table | Existing index | Search key | Existing purpose |
| --- | --- | --- | --- |
| categories | categories_pkey | id | Category primary-key lookup and joins |
| categories | categories_name_key | name | Unique category names and seed lookups |
| platforms | platforms_pkey | id | Platform primary-key lookup and joins |
| platforms | platforms_name_key | name | Unique platform names and seed lookups |
| items | items_pkey | id | Inventory CRUD and sale-to-item joins |
| sales | sales_pkey | id | Sale CRUD |
| sales | sales_item_id_key | item_id | One sale per item; item-to-sale lookup/join |

No additional index is created on an already-indexed primary key or item_id.
The application does not currently offer category-filtered inventory search;
the category index is justified by the actual profitability report filter.

## 2. Changes made

Three nonunique ordered B-tree indexes now exist in the live vendalyt database:

| Index | Table | Search key | Type | Supported conceptual SQL | Actual feature/function | Justification |
| --- | --- | --- | --- | --- | --- | --- |
| idx_items_category_id | items | category_id | B-tree, single attribute | WHERE items.category_id = :category_id | Category-filtered profitability report; reports.report_conditions, sales_query, financial_totals | Find matching items, then join their sales using existing keys |
| idx_sales_sale_date | sales | sale_date | B-tree, single attribute | WHERE sale_date >= :start_date AND sale_date <= :end_date | Date-filtered profitability report; reports.report_conditions, sales_query, financial_totals | Ordered date-range access without a platform restriction |
| idx_sales_platform_date | sales | (platform_id, sale_date) | B-tree, composite | WHERE platform_id = :platform_id AND sale_date BETWEEN :start_date AND :end_date | Platform/date profitability report; reports.report_conditions, sales_query, financial_totals | Equality on the leading platform, followed by a date range |

Indexes were added to SQLAlchemy metadata for fresh databases. A separate,
three-line repeatable SQL script installs them on existing tables. Merely
changing metadata or rerunning create_all is not assumed to migrate existing
tables. The SQL script was actually executed against the existing database.

The four sampled post-install report plans did NOT select any of these three
new indexes on the tiny current dataset. Their existence/correct definitions
are verified; runtime improvement and new-index usage are not claimed.

## 3. Files changed

- backend/models.py: three new Index declarations, preserving every existing
  column, relationship, and constraint.
- backend/sql/stage3_indexes.sql: complete repeatable DDL for the existing database.
- backend/tests/test_stage3_indexes.py: three real PostgreSQL integration tests.
- docs/stage3-phase2-indexes.md: this numbered explanation and verification report.

No routes, frontend files, dependencies, or isolation settings were changed.
Earlier security tests and course_materials were already untracked at phase start;
this phase does not claim those files as new work or commit/push any files.

## 4. Line-by-line explanation

### backend/models.py — relevant modified sections

Existing responsibility: define tables and relational integrity. New responsibility:
include the physical index definitions when SQLAlchemy creates fresh tables.
app.py init-db and the existing test fixtures consume this metadata. Queries
remain in routes/reports.py. These declarations do not change response fields.

Complete modified Item table-arguments section (actual source line numbers):

```text
 35 |     __table_args__ = (
 36 |         db.Index("idx_items_category_id", "category_id"),
 37 |         db.CheckConstraint("purchase_price >= 0 AND purchase_price <> 'NaN'::numeric"),
 38 |         db.CheckConstraint("length(trim(name)) > 0"),
 39 |         db.CheckConstraint("length(trim(condition)) > 0"),
 40 |     )
```

- Line 35: Start the tuple of Item table-level objects; Python's trailing commas
  separate its Index/CheckConstraint objects.
- Line 36: Declare the named index on the category_id column of items. A string
  column name is resolved against this table's metadata; it is not user input.
  PostgreSQL uses B-tree by default for this ordinary declaration.
- Line 37: Preserve the existing nonnegative/non-NaN purchase-price check.
- Line 38: Preserve the existing nonblank item-name check.
- Line 39: Preserve the existing nonblank condition check.
- Line 40: Close the table-arguments tuple. Only line 36 is newly added here.

Complete modified Sale table-arguments section:

```text
 54 |     __table_args__ = (
 55 |         db.Index("idx_sales_sale_date", "sale_date"),
 56 |         db.Index("idx_sales_platform_date", "platform_id", "sale_date"),
 57 |         db.CheckConstraint("sale_price >= 0 AND sale_price <> 'NaN'::numeric"),
 58 |         db.CheckConstraint("shipping_cost >= 0 AND shipping_cost <> 'NaN'::numeric"),
 59 |         db.CheckConstraint("fee_percentage BETWEEN 0 AND 100"),
 60 |     )
```

- Line 54: Start Sale's table-level tuple.
- Line 55: Declare the named sale_date index for date-only range restrictions.
- Line 56: Declare the composite index, with platform_id BEFORE sale_date.
  This column order is part of the search key and must match the SQL script.
- Line 57: Preserve the sale-price check.
- Line 58: Preserve the shipping-cost check.
- Line 59: Preserve the fee-percentage range check.
- Line 60: Close the tuple. Only lines 55–56 are newly added here.

### backend/sql/stage3_indexes.sql — complete new file

Purpose: apply the same physical design to an already-existing database without
recreating tables. Run explicitly using psql; it is not automatically executed
by the web application on every startup. models.py handles fresh-table metadata;
this script handles existing-table installation.

```text
  1 | CREATE INDEX IF NOT EXISTS idx_items_category_id ON items USING btree (category_id);
  2 | CREATE INDEX IF NOT EXISTS idx_sales_sale_date ON sales USING btree (sale_date);
  3 | CREATE INDEX IF NOT EXISTS idx_sales_platform_date ON sales USING btree (platform_id, sale_date);
```

- Line 1: CREATE INDEX adds the named nonunique category access structure to items.
  IF NOT EXISTS skips an existing relation of that name. USING btree selects the
  ordered index type explicitly. Parentheses identify its category_id search key;
  the semicolon ends the SQL command.
- Line 2: Create the named sales date index with the same repeatability guard and
  explicit type, using sale_date as its single-attribute search key.
- Line 3: Create the named composite sales index using the ordered pair
  (platform_id, sale_date). Repeated platform/date values remain legal because
  this is not CREATE UNIQUE INDEX.

IF NOT EXISTS alone does not prove an existing index has the intended definition.
The tests and live catalog verification separately check the table, column order,
access method, validity, readiness, and nonunique status. The script does not
silently replace an unrelated/wrong preexisting definition.

### backend/tests/test_stage3_indexes.py — complete new file

Purpose: verify metadata, existing-database installation, repeatability, data
preservation, and report integration using the existing isolated-schema fixture.
Python unittest discovers the file. It reads the actual SQL script and imports
real models/endpoints; it adds no production feature or dependency.

```text
  1 | import unittest
  2 | from decimal import Decimal
  3 | from pathlib import Path
  4 |
  5 | from sqlalchemy import inspect, text
  6 |
  7 | import test_items
  8 | from backend.models import Item, Platform, Sale, db
  9 |
 10 |
 11 | EXPECTED = {
 12 |     'idx_items_category_id': ('items', ['category_id']),
 13 |     'idx_sales_sale_date': ('sales', ['sale_date']),
 14 |     'idx_sales_platform_date': ('sales', ['platform_id', 'sale_date']),
 15 | }
 16 | SCRIPT = Path(__file__).resolve().parents[1] / 'sql' / 'stage3_indexes.sql'
 17 |
 18 |
 19 | class IndexTests(unittest.TestCase):
 20 |     setUp = test_items.InventoryTests.setUp
 21 |     tearDown = test_items.InventoryTests.tearDown
 22 |
 23 |     def declared_indexes(self):
 24 |         return {index.name: index for table in (Item.__table__, Sale.__table__) for index in table.indexes}
 25 |
 26 |     def remove_test_indexes(self):
 27 |         db.session.remove()
 28 |         for index in self.declared_indexes().values():
 29 |             index.drop(bind=self.connection)
 30 |
 31 |     def apply_script(self):
 32 |         for statement in SCRIPT.read_text().split(';'):
 33 |             if statement.strip():
 34 |                 self.connection.exec_driver_sql(statement)
 35 |
 36 |     def assert_index_definitions(self):
 37 |         for name, (table, columns) in EXPECTED.items():
 38 |             reflected = {entry['name']: entry for entry in inspect(self.connection).get_indexes(table)}
 39 |             self.assertIn(name, reflected)
 40 |             self.assertEqual(reflected[name]['column_names'], columns)
 41 |             self.assertFalse(reflected[name]['unique'])
 42 |             row = self.connection.execute(text('''
 43 |                 SELECT am.amname, ix.indisvalid, ix.indisready, ix.indisclustered
 44 |                 FROM pg_index AS ix
 45 |                 JOIN pg_class AS idx ON idx.oid = ix.indexrelid
 46 |                 JOIN pg_namespace AS ns ON ns.oid = idx.relnamespace
 47 |                 JOIN pg_am AS am ON am.oid = idx.relam
 48 |                 WHERE ns.nspname = current_schema() AND idx.relname = :name
 49 |             '''), {'name': name}).one()
 50 |             self.assertEqual(tuple(row), ('btree', True, True, False))
 51 |
 52 |     def test_new_schema_has_declared_indexes(self):
 53 |         self.assertEqual(set(self.declared_indexes()), set(EXPECTED))
 54 |         self.assert_index_definitions()
 55 |
 56 |     def test_existing_schema_script_is_repeatable_and_preserves_data(self):
 57 |         created = self.client.post('/api/items', json=self.payload).json
 58 |         self.remove_test_indexes()
 59 |         before = {entry['name'] for table in ('items', 'sales') for entry in inspect(self.connection).get_indexes(table)}
 60 |         constraints = {table: inspect(self.connection).get_foreign_keys(table) for table in ('items', 'sales')}
 61 |         self.apply_script()
 62 |         self.apply_script()
 63 |         self.assert_index_definitions()
 64 |         after = {entry['name'] for table in ('items', 'sales') for entry in inspect(self.connection).get_indexes(table)}
 65 |         self.assertEqual(after, before | set(EXPECTED))
 66 |         for table in constraints:
 67 |             self.assertEqual(inspect(self.connection).get_foreign_keys(table), constraints[table])
 68 |         item = db.session.get(Item, created['id'])
 69 |         self.assertEqual((item.name, item.purchase_price), (self.payload['name'], Decimal('100.10')))
 70 |         self.assertEqual(len(self.client.get('/api/items').json), 1)
 71 |
 72 |     def test_filtered_report_is_unchanged_after_install(self):
 73 |         item = self.client.post('/api/items', json=self.payload | {'purchase_price': '100.00'}).json
 74 |         platform = Platform(name='Index test platform', fee_percentage=Decimal('10.00'))
 75 |         db.session.add(platform)
 76 |         db.session.commit()
 77 |         body = dict(item_id=item['id'], platform_id=platform.id, sale_price='160.00',
 78 |                     shipping_cost='10.00', sale_date='2026-11-02')
 79 |         self.assertEqual(self.client.post('/api/sales', json=body).status_code, 201)
 80 |         self.remove_test_indexes()
 81 |         filters = dict(category_id=self.category_id, platform_id=body['platform_id'],
 82 |                        start_date='2026-11-02', end_date='2026-11-02')
 83 |         response = self.client.get('/api/reports/profit', query_string=filters)
 84 |         self.assertEqual(response.status_code, 200)
 85 |         before = response.json
 86 |         self.assertEqual(before['totals']['net_profit'], '34.00')
 87 |         db.session.remove()
 88 |         self.apply_script()
 89 |         self.assert_index_definitions()
 90 |         self.assertEqual(self.client.get('/api/reports/profit', query_string=filters).json, before)
```

- **Lines 1–3:** Import unittest, exact Decimal for monetary fixtures, and Path for locating the checked-in SQL script. These are standard-library modules, not new dependencies.
- **Lines 4–8:** Separate imports. SQLAlchemy inspect reads schema/index metadata and text wraps the fixed catalog SELECT. Import test_items as a module to reuse its fixture without rediscovering its test class; import the actual models/shared session.
- **Lines 9–16:** Separate declarations. EXPECTED maps each required index name to its table and ordered column list, explicitly distinguishing a single search attribute from the composite key. SCRIPT resolves this file, walks from tests to backend, and appends sql/stage3_indexes.sql, independent of the terminal working directory.
- **Lines 17–21:** Declare IndexTests and reuse the existing transaction-isolated setUp/tearDown methods. Each test gets its own schema/tables and a connection-bound Flask session; the outer transaction is rolled back at teardown.
- **Lines 22–24:** declared_indexes builds a dictionary from the Item/Sale metadata Index objects. The nested comprehension walks the two tables then their explicitly declared indexes and keys each object by its name. Primary-key/unique constraints are separate metadata objects and are not removed by this helper.
- **Lines 25–29:** remove_test_indexes first removes the scoped session, rolling back its current read savepoint while leaving earlier committed fixture savepoints inside the outer transaction. Drop only the three declared indexes on this test connection. The test search_path points only to its temporary schema; this simulates a pre-index installation without dropping application/public indexes or tables.
- **Lines 30–34:** apply_script reads the checked-in three-statement file, splits at semicolons, skips the trailing empty piece, and executes each fixed DDL statement on the isolated connection. This deliberately simple splitter is only for this known script, not a general SQL/procedure parser. No user input is inserted into SQL.
- **Lines 35–41:** For each expected name/table/column sequence, create a fresh Inspector so reflection does not reuse cached pre-install information. Map reflected indexes by name; require presence, exact column ordering, and nonunique status. The report search keys must allow repeated categories/platforms/dates.
- **Lines 42–44:** Start a bound catalog query selecting access method, validity, readiness, and clustering marker. pg_index stores index metadata; its row is aliased ix.
- **Lines 45–47:** Join pg_class to identify the index relation, pg_namespace to identify its schema, and pg_am to identify its access method. These are PostgreSQL catalogs used only for verification, not new application tables.
- **Lines 48–50:** Limit the query to this connection’s current test schema and pass the index name as a separate :name value. one requires exactly one result. Compare its tuple with btree/valid/ready/not-marked-clustered; this verifies the actual database rather than only Python declarations.
- **Lines 51–54:** The fresh-schema test requires exactly the three planned metadata indexes and checks their actual PostgreSQL definitions. Existing fixture create_all creates them because the test tables themselves are new.
- **Lines 55–60:** The existing-schema test creates one item through the real API, removes only disposable test indexes, records reflected non-primary index names, and saves the items/sales foreign-key definitions before installation.
- **Lines 61–65:** Run the exact SQL script twice, verify all resulting definitions, reflect names again, and require the previous names plus exactly the expected three. before | set(EXPECTED) is set union; it detects missing or extra/duplicated named indexes.
- **Lines 66–70:** Require foreign-key definitions unchanged, reload the created Item, compare exact name/Decimal purchase cost, and require exactly one listed item. Index creation must preserve records and relationships, not just succeed syntactically.
- **Lines 71–76:** The report-preservation test creates a $100 inventory item through the real endpoint, adds a test platform with 10% fee, and commits its fixture savepoint to obtain its ID.
- **Lines 77–82:** Build and POST a valid $160 sale with $10 shipping, require HTTP 201, then remove only the temporary schema’s three indexes. Set all four real report filters using valid category/platform IDs and an inclusive same-day date range.
- **Lines 83–86:** Request the actual profitability report without the new indexes, require HTTP 200, retain its whole JSON response, and verify the canonical $34 profit.
- **Lines 87–90:** Remove the read session so its savepoint is released by rollback, apply the SQL script on the outer test connection, verify definitions, and require the complete filtered report JSON to equal its pre-install result. Teardown rolls back all test schema/data changes.

### Why this approach

Three metadata declarations plus three familiar SQL statements are sufficient.
There is no need for a migration framework, custom indexing data structure,
large benchmark fixture, or rewritten report route. Tests exercise the real
PostgreSQL schema and the real filtered report rather than assuming a Python
Index object means its corresponding database index exists.

## 5. Course concept mapping and reasoning

Primary reference: course_materials/Indexes_slides (2).pdf. Slide numbers below
are one-based PDF pages, matching the printed numbers on the cited slides.

| Technique/decision | Lecture filename | Slides | Concept | Classification |
| --- | --- | --- | --- | --- |
| Search keys category_id, sale_date, (platform_id,sale_date) | Indexes_slides (2).pdf | 26 | A search key need not be a primary/candidate key; (k,r) entries | COURSE CONCEPT |
| Ordered date index instead of hash | Indexes_slides (2).pdf | 38–43, 55, 68–71 | Tree traversal, ordered leaves, equality/range vs equality-only hashing | APPLICATION OF COURSE CONCEPT |
| Platform equality first, date range second | Indexes_slides (2).pdf | 74–79 | Composite keys and adjacent matching entries | APPLICATION OF COURSE CONCEPT |
| Category filter followed by item-to-sale join | Indexes_slides (2).pdf | 85–90 | Selectivity, WHERE attributes, join indexes | APPLICATION OF COURSE CONCEPT |
| Three CREATE INDEX statements | Indexes_slides (2).pdf | 91 | SQL index creation | COURSE CONCEPT |
| Three SQLAlchemy Index declarations | Indexes_slides (2).pdf; SQLInCode_slides (1).pdf | 91; 20–23 | Apply physical design through existing ORM metadata | APPLICATION OF COURSE CONCEPT |
| Ordinary, not physically maintained clustered indexes | Indexes_slides (2).pdf | 31–35, 56 | Clustered versus unclustered record organization | APPLICATION OF COURSE CONCEPT |
| Honest scan selection and maintenance discussion | Indexes_slides (2).pdf | 11–15, 25–30, 85–90 | Pages, I/O, selectivity, space/write costs | COURSE CONCEPT |
| PostgreSQL catalog inspection and EXPLAIN | Indexes_slides (2).pdf | 90–91 | Verify implemented physical access structures and supported queries | NECESSARY EXTENSION |
| IF NOT EXISTS and transactional script invocation | Indexes_slides (2).pdf; TransactionsConcurrency_slides (2).pdf | 91; 9–11 | Safely apply existing-schema changes without replacing records | NECESSARY EXTENSION |
| Reused temporary schemas and rollback fixtures | TransactionsConcurrency_slides (2).pdf | 9–11 | Safe verification using rollback | NECESSARY EXTENSION |

No optional extension is implemented. The exact PostgreSQL catalogs, driver
EXPLAIN invocation, and IF NOT EXISTS clause are not claimed to appear on those
lecture slides; they are small verification/install adaptations of the concepts.

### Search keys and (k, r)

- Category index: k is a category ID; r refers to a matching item record.
- Date index: k is a sale date; r refers to a sale record.
- Composite index: k is (platform ID, sale date); r refers to a sale record.

The record reference is conceptual physical-location information; it need not
be the logical primary key itself. Many rows may share each of these search
keys. Primary/candidate keys identify unique tuples; an index search key has a
different purpose and does not have to be unique (slide 26).

### B+ tree concepts versus PostgreSQL B-tree

The lecture's ordered-tree model uses a root, internal separator keys/pointers,
and ordered leaf entries. Equality lookup follows a tree path; a range query
locates the start then follows the ordered leaf range. PostgreSQL calls its
ordinary ordered access method B-tree. This uses the same useful equality/range
concepts without claiming every internal layout, degree rule, or diagram is an
exact description of PostgreSQL implementation details. We use PostgreSQL's
implementation; we do not implement a tree ourselves.

Hashing maps a key into a bucket and is suitable for equality. It does not supply
the ordered date traversal needed by the report. A hash index could support pure
category equality, but a normal B-tree already supports that query using the
existing stack and avoids introducing a separate index type without a need.

### Why the composite order and separate date index

Within one platform, the composite index keeps sale dates ordered, matching
platform_id = value AND a date range. The platform is the leading search-key
attribute, just as slide 79 puts equality age before range salary. It can also
support platform-only restrictions through that leading key. It does not provide
the same leading date ordering as the date-only index when no platform is
specified. The two definitions are therefore not simply duplicates. A separate
platform-only index would duplicate the useful leading key and was not added.

### Clustered versus unclustered

All three new indexes are ordinary secondary B-tree indexes, not a maintained
physically clustered table organization. Catalog checks show indisclustered=false.
No CLUSTER command or physical table reorganization was used. A primary-key
index also does not, by itself, make PostgreSQL maintain physical row sorting.
This is an important PostgreSQL adaptation of the lecture's general examples.

Clustered organization can keep range-matching records on nearby pages. With an
unclustered index, matching records can be spread across many heap pages, so
fetching a large fraction of the table may cost more than scanning it once.

### Page I/Os, selectivity, and costs

A full scan examines the table's pages. A useful selective index can locate a
small matching key set and reduce the number of data pages fetched. For large
tables, narrower index entries may require fewer pages and be more likely to fit
in buffers than complete item/sale records. Small indexes also have fixed page
overheads; an index is not guaranteed to be smaller or faster on a tiny table.
No exact page-I/O reduction is asserted for this dataset.

The indexes consume storage. INSERT adds entries; changes to indexed key columns
require maintenance; deleted entries require database cleanup. More access
structures add write/maintenance work (slide 89). These are justified by actual
filter predicates, not by an assumption that every dashboard aggregate speeds up.
The unfiltered dashboard may still scan its contributing rows.

## 6. Equivalent SQL and actual verification queries

These are simplified conceptual equivalents of report filtering, not the full
SQL captured from joinedload (which includes extra aliases/columns):

```sql
SELECT sales.*
FROM sales JOIN items ON items.id = sales.item_id
WHERE items.category_id = :category_id;

SELECT * FROM sales
WHERE sale_date >= :start_date AND sale_date <= :end_date;

SELECT * FROM sales
WHERE platform_id = :platform_id
  AND sale_date >= :start_date AND sale_date <= :end_date;
```

SELECT chooses output, FROM chooses base relations, JOIN connects each sale to
its item by foreign/primary key, and WHERE selects matching records. Colon names
are bound-value placeholders in these conceptual examples, not literal psql
syntax. Production ORM values continue to be passed separately to the driver.

A simple read-only catalog query you can run in psql:

```sql
SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN ('categories', 'platforms', 'items', 'sales')
ORDER BY tablename, indexname;
```

The test's more detailed pg_index/pg_class/pg_namespace/pg_am SELECT is reproduced
and explained at lines 42–50 above. It confirms physical metadata, not stored
business rows. Index names in that query are bound parameters.

For the actual before/after plans, the audit compiled the existing
reports.sales_query(report_conditions()) with the Psycopg dialect and passed its
parameters separately to `EXPLAIN` via exec_driver_sql. Thus the plans below
refer to the application's real joined report query, not a newly invented
query. No EXPLAIN ANALYZE, forced index use, disabled sequential scans, timing
benchmark, or large synthetic dataset was used.

## 7. Integration walkthrough

```text
Analytics filter controls
→ relative /api/reports/profit request
→ Flask report_conditions() validates values
→ sales_query()/financial_totals() use fixed columns and bound parameters
→ PostgreSQL optimizer considers existing and new physical indexes
→ chosen execution plan retrieves/aggregates matching stored rows
→ unchanged JSON response
→ unchanged React totals/report table
```

The new indexes change available access paths, not the meaning of WHERE/JOIN,
financial formulas, or the API contract. Existing dynamic lookup routes are
unchanged. CRUD continues to commit writes; PostgreSQL maintains applicable
indexes automatically. No application code must manually insert index entries.

Fresh installation: model metadata → init-db/create_all → new tables plus their
indexes. Existing installation: explicit psql SQL script → index DDL transaction
→ COMMIT. This does not drop/recreate tables or rewrite financial records.

## 8. Testing and observed plans

### Commands actually executed

Focused tests, from the project root:

```sh
env PYTHONDONTWRITEBYTECODE=1 backend/.venv/bin/python -m unittest discover -s backend/tests -p test_stage3_indexes.py -v
```

Install command, executed twice against the existing database:

```sh
/opt/homebrew/opt/postgresql@17/bin/psql -h /private/tmp -p 5433 -d vendalyt -v ON_ERROR_STOP=1 --single-transaction -f backend/sql/stage3_indexes.sql
```

ON_ERROR_STOP stops on an SQL error; --single-transaction wraps the whole file
so successful installation commits together. The first run reported three CREATE
INDEX commands. The second produced the expected already-exists/skipping notices.
Its success does not replace the separate definition verification.

Full regression:

```sh
env PYTHONDONTWRITEBYTECODE=1 backend/.venv/bin/python -m unittest discover -s backend/tests -v
```

From frontend:

```sh
npm run lint
npm run build -- --outDir /private/tmp/vendalyt-stage3-phase2-build --emptyOutDir
```

| Check | Expected | Actual |
| --- | --- | --- |
| Focused index suite | 3 pass | 3 passed, 0 failed |
| Complete suite including prior security tests | 33 pass | 33 passed, 0 failed |
| First live SQL installation | Add exactly 3 indexes | Passed: 7 → 10 indexes |
| Second live installation | Skip existing names | Passed: no duplicates |
| Definitions | Correct table/key order, nonunique B-tree, valid/ready | Passed |
| Existing constraints/indexes | Preserved | Catalog definitions matched |
| Application records | Identical contents | All four table SHA-256 fingerprints matched |
| Seven read endpoints | Same JSON before/after | Passed, each HTTP 200 |
| Filtered report installation test | Same rows/totals | Passed, including $34 canonical profit |
| Frontend lint/build | Pass | Passed with Vite 8.2.2 |

Live row counts stayed categories=5, platforms=4, items=7, sales=4. The seven
compared routes were health, categories, platforms, items, sales, profit report,
and summary report. Their responses and all row fingerprints matched. A second
fingerprint check after the complete regression suite also passed.

No test failures were encountered. Browser interaction was not rerun: frontend
code and API response contracts were not changed. Actual Flask/PostgreSQL
integration and read responses were verified; build/lint are not claimed as
browser tests.

### Actual plan observations

Before installation, the sampled date and platform/date queries scanned sales
sequentially; category filtering scanned items and could use sales_item_id_key
for its join. After installation, all four sampled filter plans still chose
sequential scans of their small filtered base tables, while some lookup joins
used existing primary-key indexes. None selected a new index.

The excerpts below are actual post-install EXPLAIN lines for the existing report
query. Only relevant scan/filter lines are reproduced; they are not complete
plans. Plans are estimates, not measured runtimes. Different optimizer estimates
after index creation do not by themselves establish a speed improvement.

**date_range** — actual parameters: `{"end_date": "2026-11-02", "start_date": "2026-11-02"}`

```text
              Join Filter: (items_1.id = sales.item_id)
                    Join Filter: (sales.item_id = items.id)
                          ->  Seq Scan on sales  (cost=0.00..1.06 rows=1 width=60)
                                Filter: ((sale_date >= '2026-11-02'::date) AND (sale_date <= '2026-11-02'::date))
                    ->  Seq Scan on items  (cost=0.00..1.07 rows=7 width=4)
              ->  Seq Scan on items items_1  (cost=0.00..1.07 rows=7 width=544)
```

**category** — actual parameters: `{"category_id": 3}`

```text
              Join Filter: (items_1.id = sales.item_id)
                          Join Filter: (sales.item_id = items.id)
                          ->  Seq Scan on items  (cost=0.00..1.09 rows=1 width=4)
                                Filter: (category_id = 3)
                          ->  Seq Scan on sales  (cost=0.00..1.04 rows=4 width=60)
              ->  Seq Scan on items items_1  (cost=0.00..1.07 rows=7 width=544)
```

**platform_date** — actual parameters: `{"end_date": "2026-11-02", "platform_id": 1, "start_date": "2026-11-02"}`

```text
              Join Filter: (items_1.id = sales.item_id)
                    Join Filter: (sales.item_id = items.id)
                          ->  Seq Scan on sales  (cost=0.00..1.07 rows=1 width=60)
                                Filter: ((sale_date >= '2026-11-02'::date) AND (sale_date <= '2026-11-02'::date) AND (platform_id = 1))
                    ->  Seq Scan on items  (cost=0.00..1.07 rows=7 width=4)
              ->  Seq Scan on items items_1  (cost=0.00..1.07 rows=7 width=544)
```

**combined** — actual parameters: `{"category_id": 3, "end_date": "2026-11-02", "platform_id": 1, "start_date": "2026-11-02"}`

```text
              Join Filter: (items_1.id = sales.item_id)
                          Join Filter: (sales.item_id = items.id)
                          ->  Seq Scan on sales  (cost=0.00..1.07 rows=1 width=60)
                                Filter: ((sale_date >= '2026-11-02'::date) AND (sale_date <= '2026-11-02'::date) AND (platform_id = 1))
                          ->  Seq Scan on items  (cost=0.00..1.09 rows=1 width=4)
                                Filter: (category_id = 3)
              ->  Seq Scan on items items_1  (cost=0.00..1.07 rows=7 width=544)
```


Seq Scan reads the relation's rows and applies its filter. An Index Scan uses a
named access structure to find records; an Index Only Scan can sometimes get
needed values from an index subject to visibility checks. The pre-install
platform/date plan included an existing items_pkey Index Only Scan, not a new
index. No Bitmap Index Scan is claimed here.

With four sales and seven items, reading the small tables directly can be cheaper
than traversing an index and fetching heap rows. The implementation supplies
meaningful access paths as data grows without forcing the optimizer's choice.

## 9. Professor demonstration

1. Show the three-line SQL script. Explain that these are nonunique physical
   access structures; they neither add business tables nor enforce new rules.
2. Show the three declarations in models.py, and distinguish fresh-table metadata
   creation from the explicit script used for the existing database.
3. Run the pg_indexes query above to show all ten real indexes, including the
   original primary-key and unique indexes.
4. Show reports.py report_conditions() and sales_query()/financial_totals(). Point
   to category equality, platform equality, and inclusive sale-date ranges.
5. Explain (k,r) using the composite (platform_id,sale_date) example and cite
   Indexes slides 26 and 79. Platform is equality; date is the trailing range.
6. Explain B-tree versus hash and ordinary secondary versus physically clustered
   organization. Do not call PostgreSQL's primary-key index a maintained cluster.
7. Show the recorded plan excerpts honestly: these small tables still get scanned.
   The rubric evidence is the real indexes, their relationship to actual queries,
   valid reasoning, and verification—not a manufactured speedup.
8. Run the focused index tests. Explain that test-only index drops affect only
   disposable temporary schemas and are rolled back; no application index/table
   is dropped by the installation script.

Suggested short explanation:

“I added indexes for the actual report search keys. Category is an equality
condition, sale date is a range, and the composite key puts platform equality
before the date range. PostgreSQL maintains these indexes when records change.
They add space and write costs, so I avoided duplicating the primary/unique
indexes. On this tiny dataset the optimizer still prefers scans; I did not force
an index or claim a measured improvement.”

## 10. Issues and limitations

All three indexes are installed and verified, but none was selected by the four
sampled current report plans. Index availability is not a promise of faster
execution for every dataset/query. No large benchmark dataset or forced planner
setting was introduced.

Normal CREATE INDEX can block writes while building; for this tiny course
installation the operation completed successfully. No concurrent index-build
framework or production migration infrastructure was introduced.

IF NOT EXISTS skips names and cannot repair a wrong preexisting definition.
Check definitions before relying on an installation; do not silently drop a
user-managed object. New-database metadata and the SQL script intentionally
repeat the same three definitions and must remain synchronized; tests check both.

The tests drop only their temporary schema's added indexes to simulate upgrading
an existing database. Existing public/application indexes and all records were
preserved. No table was dropped or recreated in the application database.

No frontend redesign, dependency change, cloud deployment, Git commit/push,
isolation-level change, explicit row locking, or concurrency demonstration was
performed. Those last transaction topics belong to Phase 3. STAGE3_NOTES.md is
reserved for the final integration/documentation phase.

## 11. Readiness

Stage 3 Phase 2 is complete: three justified indexes exist, their definitions
and installation are tested, existing records/contracts are preserved, and the
current optimizer behavior is documented without invented improvements.

Stop and wait for explicit approval before Phase 3 (transactions and isolation),
as required by the user's Stage 3 instructions.
