# Vendalyt — CS348 Stage 3 notes

Stage 3 adds verification and three PostgreSQL indexes to the existing application.
The individual implementation records are in [Phase 1](docs/stage3-phase1-security.md),
[Phase 2](docs/stage3-phase2-indexes.md), [Phase 3](docs/stage3-phase3-transactions.md),
and [Phase 4](docs/stage3-phase4-integration.md).

## A. SQL injection

Existing SQLAlchemy ORM expressions bind values separately from SQL. Examples:
`create_sale` in `backend/routes/sales.py` and item creation/update in
`backend/routes/items.py`. Report conditions in `backend/routes/reports.py`
use fixed columns, validated positive integer IDs, and parsed dates. They never
accept arbitrary SQL identifiers or concatenate user text into query strings.
ORM query construction is an application of SQLInCode slides 20–27; parameter
binding is illustrated on slide 16 and injection on slide 29.

`backend/tests/test_stage3_security.py` verifies apostrophes and SQL-shaped names
remain literal data; observes separate SQL placeholders and bound parameters;
rejects invalid typed inputs and unknown/repeated report filters; and checks
actual driver preparation through `pg_prepared_statements` on the same connection.
Psycopg's configured default preparation threshold is 5. Repeated ORM lookups
produce a server statement with `$1::VARCHAR`. Parameter binding protects values
before that threshold too. This is ORM plus driver preparation, not a claim that
the application issues explicit SQL PREPARE commands or uses stored procedures.
See the Phase 1 walkthrough for the observed statement and individual assertions.

## B. Indexes

The following nonunique PostgreSQL B-tree indexes are declared in
`backend/models.py` and installed idempotently using `backend/sql/stage3_indexes.sql`:

| Index | Ordered columns | Intended report condition |
| --- | --- | --- |
| idx_items_category_id | items(category_id) | Category filtering/join |
| idx_sales_sale_date | sales(sale_date) | Inclusive date range without platform |
| idx_sales_platform_date | sales(platform_id, sale_date) | Platform equality followed by date range |

The composite order follows Indexes slides 74–79: equality first, then range.
B-trees support equality and ranges (slides 38–43, 55). A search key need not be
unique (slide 26). These indexes are not physically maintained clustered indexes.
Existing primary-key and unique indexes remain; no duplicate sales.item_id index
was added. There are ten indexes across the four application tables after installation.
Indexes cost storage and write maintenance (slide 89).

Actual EXPLAIN comparisons for date, category, platform/date, and combined filters
on the small demo dataset did **not** select any of the three new indexes. The
planner still favored sequential scans, sometimes with existing lookup PK indexes.
This verifies installation and suitable key structure, not a measured speedup.
No forced planner settings or large synthetic benchmark were used. The Phase 2
walkthrough records the plans and unchanged report results. Tests verify catalog
columns/order/type/readiness and repeatable installation against isolated tables.

## C. Transactions and isolation

Item/sale mutations call `db.session.commit()`. Global database exception handlers
in `backend/app.py` roll back and return generic errors. `sales.item_id` is unique,
so concurrent requests cannot commit two sales for the same item. Validation alone
cannot prevent that race. No application-wide isolation setting was changed:
PostgreSQL uses READ COMMITTED.

Four independent-connection tests in `backend/tests/test_stage3_transactions.py`
use committed fixtures in their own temporary schema and remove that schema afterward:

1. A successful API sale is visible from a different connection after commit.
2. A writer sees its temporary price 125; rollback leaves stored price 100.
3. Within one READ COMMITTED reader transaction, price is 100 while another
   transaction's 120 is uncommitted; after writer commit, a later SELECT sees 120.
4. Two actual HTTP sale requests pass validation before insertion. T1 inserts;
   T2 waits, confirmed through `pg_blocking_pids`. T1 commits; T2 receives PostgreSQL
   unique violation 23505, rolls back, and returns HTTP 409. Exactly one sale remains.

The fourth test demonstrates real database conflict handling, not a mocked error.
The unique constraint supplies this invariant without promising serializability
for every application operation. PostgreSQL uses MVCC and locking; it is not the
lecture's pure Strict Two-Phase Locking implementation. In the lecture lock matrix,
S/S is compatible, S/X and X/X conflict; strict 2PL holds locks until commit/abort.

| Isolation level | Relevant behavior |
| --- | --- |
| READ UNCOMMITTED | PostgreSQL treats it as READ COMMITTED |
| READ COMMITTED | No dirty reads; later statements can see newly committed data |
| REPEATABLE READ | PostgreSQL transaction snapshot prevents nonrepeatable reads and phantoms; serialization anomalies can remain |
| SERIALIZABLE | Strongest guarantee; applications must handle serialization failures/retries |

Retaining READ COMMITTED suits the demonstrated unique-sale invariant and existing
short CRUD transactions. The report rows and totals are separate SELECTs: concurrent
commits can make their snapshots differ. No claim of a single consistent report
snapshot or general serializable business logic is made. Durability depends on
normal PostgreSQL storage settings; a transaction is not a backup.

## D. AI usage disclosure

**Student-confirmed account:** Only Codex was used. The student wrote most of the
backend queries and database work, originated the indexes and alternative approaches,
and chose the intended isolation approaches. Codex helped implement those choices
and integrate the components smoothly. The project direction and design decisions
were the student's, supported by AI assistance.

**Assistance evidenced in this conversation:** Codex assisted with implementation,
source explanations, index installation/inspection, automated security/index/
transaction tests, integration checks, and documentation. The recorded automated
test results below were run by Codex. The student asked questions about backend
validation, PostgreSQL data flow, dynamic dropdown queries, running the app, and
course requirements. No additional claim is made that the student personally ran
all tests or reviewed every generated line. The source and walkthroughs support
further independent review and explanation in the course demonstration.

## E. Course concept mapping

Slide numbers below are one-based PDF pages; filenames refer to `course_materials/`.
Detailed discussions and source explanations are in the separate phase records.

| Implementation | Lecture filename | Slide | Concept | Classification | File/function | Explanation |
| --- | --- | --- | --- | --- | --- | --- |
| ORM value binding | SQLInCode_slides (1).pdf | 16, 20–27, 29–30 | Parameters, ORM, injection | APPLICATION OF COURSE CONCEPT | routes/items.py; routes/sales.py; reports.report_conditions | Values remain separate from SQL text |
| Actual prepared statement evidence | SQLInCode_slides (1).pdf | 11, 16, 30 | Prepared statements | NECESSARY EXTENSION | test_stage3_security.py | Psycopg threshold/catalog mechanics verify the actual driver path |
| Unique sale/FKs | RelationalModel_slides (1).pdf | 24, 26–29, 31 | Keys, referential/domain integrity | APPLICATION OF COURSE CONCEPT | models.Item, models.Sale | DB protects relationships and one sale per item |
| Report aggregates | subQueries_slides (1).pdf | 40–41 | Grouping and aggregation | APPLICATION OF COURSE CONCEPT | reports.financial_totals; grouped_profit | SQL computes totals and grouped realized profits |
| Unsold existence check | subQueries_slides (1).pdf | 30–31 | EXISTS/NOT EXISTS | APPLICATION OF COURSE CONCEPT | reports.summary_report | Unsold means no related sale |
| Base-table modifications | Views_Nulls_Updates_slides (1).pdf | 37–50 | INSERT/UPDATE/DELETE | APPLICATION OF COURSE CONCEPT | routes/items.py; routes/sales.py | CRUD persists to PostgreSQL base tables |
| ORM instead of new procedures | StoredProcedures_triggers_slides (1).pdf | 4, 18, 20, 23 | Code/SQL placement and constraints | COURSE CONCEPT | Existing route/model architecture | No new procedure or trigger needed for the demonstrated invariant |
| B-tree/composite indexes | Indexes_slides (2).pdf | 26, 38–43, 55, 74–79, 89–91 | Search keys, ranges, key order, costs | APPLICATION OF COURSE CONCEPT | models.py; sql/stage3_indexes.sql | Equality-before-range and separate date index |
| Planner/catalog inspection | Indexes_slides (2).pdf | 90–91 | Choosing/verifying indexes | NECESSARY EXTENSION | test_stage3_indexes.py; Phase 2 EXPLAIN record | PostgreSQL-specific evidence; no invented speedup |
| Commit/rollback | TransactionsConcurrency_slides (2).pdf | 7, 9–11, 17 | Transaction boundaries and ACID | APPLICATION OF COURSE CONCEPT | sales.create_sale; app.integrity_error/database_error | Success commits; failed writes roll back |
| Competing sale requests | TransactionsConcurrency_slides (2).pdf | 15, 19–23, 30–36 | Check-then-act, schedules, conflicts | APPLICATION OF COURSE CONCEPT | test_concurrent_sale_requests_wait_then_one_rolls_back | Observes blocking and unique-constraint protection |
| Isolation experiment | TransactionsConcurrency_slides (2).pdf | 38–41, 49–56 | Isolation guarantees/tradeoffs | APPLICATION OF COURSE CONCEPT | test_read_committed_hides_uncommitted_and_allows_changed_read | Demonstrates statement snapshots and nonrepeatable read |
| Concurrent test orchestration | TransactionsConcurrency_slides (2).pdf | 19, 30–41 | Controlled schedules and real DB observation | NECESSARY EXTENSION | test_stage3_transactions.py | Threads/events, separate connections, pg_blocking_pids expose actual behavior |

No optional application feature, cloud deployment, authentication system, or new
runtime dependency was introduced for Stage 3.

## F. Verification, rubric, and limitations

Final local verification: **37 backend tests passed**, both Chrome browser scripts
passed, frontend lint/build passed. The full browser workflow checks inventory edit,
sale creation, $34 profit, duplicate rejection, dynamic platform choices, dashboard,
combined inclusive date/category/platform filtering, reset, sale edit to $70,
reload persistence, sale deletion restoring unsold status, empty reports, mobile
layout, and no page errors. The inventory script independently checks SQL storage
and deliberately mocks one 503 to verify error/retry UI.

From the root with PostgreSQL running:

```sh
backend/.venv/bin/python -m unittest discover -s backend/tests -v
cd frontend
npm run lint
npm run build
```

Browser commands and first-time setup are in [README.md](README.md). Existing
savepoint-based fixtures roll back; the four transaction tests create and remove
private committed schemas. Browser tests create and delete only their own named
records; generated ID sequences can advance normally. No reset/reseed is needed.
The small dataset does not establish index performance at production scale.
Chrome was tested; other browsers were not certified. No video was recorded and
no deployment or publication was performed by this phase.

| Requirement | Weight | Implementation | File/function | Course concept | Verification/status |
| --- | --- | --- | --- | --- | --- |
| A. SQL injection protection | 7% | Existing bound ORM queries plus literal/typed/preparation checks | routes/items.py; routes/reports.py; test_stage3_security.py | Parameters, ORM, prepared statements | Implemented & verified |
| B. Indexes | 6% | Three B-trees, safe install, catalog and actual plan evidence | models.py; sql/stage3_indexes.sql; test_stage3_indexes.py | Search keys, composite order, maintenance tradeoff | Implemented & verified; no measured speedup claimed |
| C. Transactions/isolation | 6% | Commit/rollback, READ COMMITTED and competing-sale experiments | app.py; routes/sales.py; test_stage3_transactions.py | ACID, schedules, isolation, conflicts | Implemented & verified |
| D. AI use | 6% | Student-confirmed disclosure distinguishing design and assistance | This section D | Transparent attribution and independent understanding | Implemented & verified as disclosure; personal demonstration remains the student's task |

These statuses describe local evidence, not a guarantee of course credit. Use the
[Stage 3 video outline](docs/demo-guide.md#stage-3-demonstration-outline-8–9-minutes)
for a separate 5–10 minute presentation. Start the application with `python3 run.py`
and open http://127.0.0.1:5173; Ctrl+C stops the application servers.

See the [Stage 3 submission checklist](docs/stage3-submission-checklist.md) for the
exact screenshot-rubric cross-check, every-index query mapping, and remaining
recording/code-access submission steps.
