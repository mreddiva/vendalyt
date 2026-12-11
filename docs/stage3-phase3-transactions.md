# Stage 3 — Phase 3: Transactions and Isolation Levels

This is CS348 Stage 3 Phase 3, separate from the old Stage 2 sales-development
phase. It verifies existing transaction behavior rather than rewriting it.
Stage 3 Phase 4 (final integration/consolidated notes) has not begun.

## 1. Existing functionality

The real sales route validates its item/platform and sale data, checks whether a
sale already exists, copies the fee percentage, adds a Sale, and commits. The
schema derives item availability from sale existence; no extra status UPDATE is
needed. The database already enforces primary keys, required foreign keys,
nonnegative monetary/fee constraints, and UNIQUE(sales.item_id).

app.py already catches IntegrityError, calls db.session.rollback(), and returns
safe JSON HTTP 409. Other database failures also roll back. SQLAlchemy begins
transactions implicitly when a session starts database work; literal BEGIN SQL
is not required in each route for a transaction to exist.

The actual application/server settings were read, not changed:

```text
transaction_isolation: read committed
default_transaction_isolation: read committed
fsync: on
synchronous_commit: on
```

The application inherits the PostgreSQL default; it does not explicitly override
isolation_level in its engine configuration.

## 2. Changes made

Added four real PostgreSQL demonstrations:

1. API COMMIT is visible from a different database session.
2. A valid UPDATE is undone by explicit ROLLBACK.
3. Two overlapping READ COMMITTED transactions prevent a dirty read but allow a
   changed/non-repeatable read after the other transaction commits.
4. Two simultaneous real sale requests both pass validation; one waits on the
   other in PostgreSQL, then returns a real unique violation/HTTP 409 after the
   first commits. Exactly one sale remains.

Production transaction handling already passed these tests, so no application
route/configuration/model/frontend changes were necessary. No global isolation
change or explicit FOR UPDATE was added. No accounts or custom lock manager
were introduced.

## 3. Files changed

- backend/tests/test_stage3_transactions.py: complete new demonstration suite.
- docs/stage3-phase3-transactions.md: this numbered source explanation, theory,
  course mapping, actual results, and professor demonstration guide.

Changes from earlier approved phases remain separate. STAGE3_NOTES.md is still
reserved for Phase 4. No deployment, Git commit, or push occurred.

## 4. Line-by-line explanation

### File overview

unittest discovers TransactionTests. It uses the real app/models/routes, existing
SQLAlchemy/Psycopg/PostgreSQL stack, and Python's standard threading tools.

Unlike the old rollback-only fixtures, independent connections must see committed
fixture tables/rows. Each test therefore creates a brand-new UUID-named PostgreSQL
namespace and commits it, directs all of its test-app connections there, performs
real commits/rollbacks, closes connections, then removes ONLY that generated
namespace. It never drops/recreates the application's public tables.

A PostgreSQL schema here is a namespace for test-owned objects. It is distinct
from the course's broader logical relational-schema definition. This isolation
mechanism is a necessary testing extension, not a new application data model.

Complete final source, with accurate file line numbers:

```text
  1 | import threading
  2 | import time
  3 | import unittest
  4 | from datetime import date
  5 | from decimal import Decimal
  6 | from uuid import uuid4
  7 |
  8 | from sqlalchemy import create_engine, event, func, text, update
  9 | from sqlalchemy.schema import CreateSchema, DropSchema
 10 |
 11 | from backend.app import create_app
 12 | from backend.models import Category, Item, Platform, Sale, db
 13 |
 14 |
 15 | class TransactionTests(unittest.TestCase):
 16 |     def setUp(self):
 17 |         self.app = create_app({'TESTING': True})
 18 |         self.context = self.app.app_context()
 19 |         self.context.push()
 20 |         self.addCleanup(self.context.pop)
 21 |         self.base_engine = db.engine
 22 |         self.addCleanup(self.base_engine.dispose)
 23 |         self.schema = 'test_tx_' + uuid4().hex
 24 |         with self.base_engine.begin() as connection:
 25 |             connection.execute(CreateSchema(self.schema))
 26 |             connection.execute(text(f'SET LOCAL search_path TO "{self.schema}"'))
 27 |             db.metadata.create_all(connection)
 28 |         self.addCleanup(self.remove_schema)
 29 |         self.engine = create_engine(self.base_engine.url, connect_args={
 30 |             'options': f'-c search_path={self.schema} -c statement_timeout=10000 -c lock_timeout=8000',
 31 |             'connect_timeout': 5,
 32 |         })
 33 |         db.engines[None] = self.engine
 34 |         category = Category(name='Transaction category')
 35 |         platform = Platform(name='Transaction platform', fee_percentage=Decimal('10.00'))
 36 |         db.session.add_all([category, platform])
 37 |         db.session.flush()
 38 |         item = Item(name='Transaction item', category_id=category.id, purchase_price=Decimal('100.00'),
 39 |                     purchase_date=date(2026, 11, 1), condition='Good')
 40 |         db.session.add(item)
 41 |         db.session.commit()
 42 |         self.item_id, self.platform_id = item.id, platform.id
 43 |         db.session.remove()
 44 |         self.body = dict(item_id=self.item_id, platform_id=self.platform_id, sale_price='160.00',
 45 |                          shipping_cost='10.00', sale_date='2026-11-02')
 46 |         self.client = self.app.test_client()
 47 |
 48 |     def remove_schema(self):
 49 |         db.session.remove()
 50 |         if hasattr(self, 'engine'):
 51 |             self.engine.dispose()
 52 |         db.engines[None] = self.base_engine
 53 |         with self.base_engine.begin() as connection:
 54 |             connection.execute(text("SET LOCAL lock_timeout = '5s'"))
 55 |             connection.execute(DropSchema(self.schema, cascade=True))
 56 |
 57 |     def test_api_commit_is_visible_on_another_connection(self):
 58 |         with self.engine.connect() as observer:
 59 |             observer_pid = observer.scalar(text('SELECT pg_backend_pid()'))
 60 |             response = self.client.post('/api/sales', json=self.body)
 61 |             self.assertEqual(response.status_code, 201)
 62 |             self.assertEqual(response.json['net_profit'], '34.00')
 63 |             self.assertNotEqual(observer_pid, db.session.scalar(text('SELECT pg_backend_pid()')))
 64 |             stored = observer.execute(db.select(Sale.sale_price, Sale.fee_percentage).where(Sale.id == response.json['id'])).one()
 65 |             self.assertEqual(tuple(stored), (Decimal('160.00'), Decimal('10.00')))
 66 |         self.assertEqual(self.client.get('/api/items').json[0]['status'], 'sold')
 67 |         print('\nCOMMIT: API returned 201; an independent connection sees the stored sale.')
 68 |
 69 |     def test_rollback_undoes_a_valid_update(self):
 70 |         with self.engine.connect() as writer:
 71 |             transaction = writer.begin()
 72 |             writer.execute(update(Item).where(Item.id == self.item_id).values(purchase_price=Decimal('125.00')))
 73 |             self.assertEqual(writer.scalar(db.select(Item.purchase_price).where(Item.id == self.item_id)), Decimal('125.00'))
 74 |             transaction.rollback()
 75 |             with self.engine.connect() as observer:
 76 |                 self.assertEqual(observer.scalar(db.select(Item.purchase_price).where(Item.id == self.item_id)), Decimal('100.00'))
 77 |         print('\nROLLBACK: writer saw 125.00; after rollback the stored price remains 100.00.')
 78 |
 79 |     def test_read_committed_hides_uncommitted_and_allows_changed_read(self):
 80 |         with self.engine.connect() as writer, self.engine.connect() as reader:
 81 |             writer_transaction = writer.begin()
 82 |             reader_transaction = reader.begin()
 83 |             for connection in (writer, reader):
 84 |                 self.assertEqual(connection.scalar(text('SHOW transaction_isolation')), 'read committed')
 85 |             self.assertNotEqual(writer.scalar(text('SELECT pg_backend_pid()')), reader.scalar(text('SELECT pg_backend_pid()')))
 86 |             price = db.select(Item.purchase_price).where(Item.id == self.item_id)
 87 |             self.assertEqual(reader.scalar(price), Decimal('100.00'))
 88 |             writer.execute(update(Item).where(Item.id == self.item_id).values(purchase_price=Decimal('120.00')))
 89 |             self.assertEqual(reader.scalar(price), Decimal('100.00'))
 90 |             writer_transaction.commit()
 91 |             self.assertEqual(reader.scalar(price), Decimal('120.00'))
 92 |             reader_transaction.commit()
 93 |         print('\nREAD COMMITTED: reader saw 100.00 before writer commit, then 120.00 in the same reader transaction.')
 94 |
 95 |     def test_concurrent_sale_requests_wait_then_one_rolls_back(self):
 96 |         checked = threading.Barrier(2)
 97 |         inserted = threading.Event()
 98 |         attempting = threading.Event()
 99 |         release = threading.Event()
100 |         pids, results, failures, sqlstates = {}, {}, [], []
101 |
102 |         def before(connection, cursor, statement, parameters, context, executemany):
103 |             label = threading.current_thread().name
104 |             if label not in ('T1', 'T2') or not statement.startswith('INSERT INTO sales'):
105 |                 return
106 |             pids[label] = cursor.connection.info.backend_pid
107 |             checked.wait(timeout=5)
108 |             if label == 'T2':
109 |                 if not inserted.wait(timeout=5):
110 |                     raise AssertionError('T1 did not insert in time.')
111 |                 attempting.set()
112 |
113 |         def after(connection, cursor, statement, parameters, context, executemany):
114 |             if threading.current_thread().name == 'T1' and statement.startswith('INSERT INTO sales'):
115 |                 inserted.set()
116 |                 if not release.wait(timeout=5):
117 |                     raise AssertionError('T1 was not released to commit.')
118 |
119 |         def database_error(context):
120 |             if threading.current_thread().name == 'T2':
121 |                 sqlstates.append(getattr(context.original_exception, 'sqlstate', None))
122 |
123 |         def request_sale(label):
124 |             try:
125 |                 with self.app.test_client() as client:
126 |                     response = client.post('/api/sales', json=self.body)
127 |                     results[label] = (response.status_code, response.json)
128 |             except Exception as error:
129 |                 failures.append((label, repr(error)))
130 |
131 |         listeners = [('before_cursor_execute', before), ('after_cursor_execute', after), ('handle_error', database_error)]
132 |         for name, callback in listeners:
133 |             event.listen(self.engine, name, callback)
134 |         threads = [threading.Thread(target=request_sale, args=(label,), name=label) for label in ('T1', 'T2')]
135 |         try:
136 |             for thread in threads:
137 |                 thread.start()
138 |             self.assertTrue(inserted.wait(timeout=5), 'T1 must insert before the observation.')
139 |             self.assertTrue(attempting.wait(timeout=5), 'T2 must attempt its insert before T1 commits.')
140 |             self.assertNotEqual(pids['T1'], pids['T2'])
141 |             blocked = False
142 |             deadline = time.monotonic() + 3
143 |             with self.engine.connect() as observer:
144 |                 while time.monotonic() < deadline:
145 |                     blockers = observer.scalar(text('SELECT pg_blocking_pids(:pid)'), {'pid': pids['T2']})
146 |                     if pids['T1'] in blockers:
147 |                         blocked = True
148 |                         break
149 |                     time.sleep(0.02)
150 |             self.assertTrue(blocked, 'PostgreSQL must actually show T2 waiting for T1.')
151 |         finally:
152 |             release.set()
153 |             for thread in threads:
154 |                 if thread.ident is not None:
155 |                     thread.join(timeout=12)
156 |             for name, callback in listeners:
157 |                 event.remove(self.engine, name, callback)
158 |         self.assertTrue(all(not thread.is_alive() for thread in threads))
159 |         self.assertEqual(failures, [])
160 |         self.assertEqual(set(results), {'T1', 'T2'})
161 |         self.assertEqual(results['T1'][0], 201)
162 |         self.assertEqual(results['T2'][0], 409)
163 |         self.assertEqual(sqlstates, ['23505'])
164 |         self.assertIn('conflicts', results['T2'][1]['error'])
165 |         self.assertNotIn('sales_item_id_key', results['T2'][1]['error'])
166 |         with self.engine.connect() as observer:
167 |             self.assertEqual(observer.scalar(db.select(func.count()).select_from(Sale).where(Sale.item_id == self.item_id)), 1)
168 |         self.assertEqual(self.client.get('/api/health').status_code, 200)
169 |         self.assertEqual(self.client.get('/api/reports/profit').json['totals']['net_profit'], '34.00')
170 |         print('\nCONCURRENT SALES: both passed validation; T2 waited for T1, then received 23505/HTTP 409 after T1 committed; exactly one sale remains.')
```

- **Lines 1–6:** Import standard-library threading, monotonic timing, unittest, dates, exact Decimal, and UUID generation. No new dependency or concurrency-testing framework is added.
- **Lines 7–12:** Separate imports. SQLAlchemy create_engine creates a test-only pool; event observes/coordinates actual executions; func builds COUNT; text wraps fixed SQL; update builds a parameterized UPDATE. CreateSchema/DropSchema safely construct namespace DDL. Import the real app factory, models, and shared db extension.
- **Lines 13–20:** Declare TransactionTests and its per-test setup. Create a testing app, push its Flask application context, and register its pop with addCleanup. Cleanup callbacks run even if a later setup/assertion fails and run in reverse registration order.
- **Lines 21–23:** Retain the application’s original engine and register its disposal. Generate a unique namespace beginning test_tx_. This identifier comes only from UUID generation, never HTTP input.
- **Lines 24–28:** Open a real transaction on the base engine. CREATE SCHEMA creates a fresh private namespace; SET LOCAL directs table creation there only during this transaction; create_all creates the existing four-table model and its indexes there. Successful exit commits the disposable schema so other connections can see it. Only then register its cleanup, avoiding deletion of a schema whose creation failed.
- **Lines 29–33:** Create a separate test engine using the existing configured URL without printing it. All its connections use only the test schema in search_path, a 10-second statement timeout, 8-second lock timeout, and 5-second connection timeout. These are test-only safeguards, not changes to production isolation/configuration. Bind this test app’s default db engine slot to that pool so real Flask routes use the private schema.
- **Lines 34–37:** Create a fixture category and platform with an exact 10% fee, add both, and flush INSERTs to obtain their primary keys. flush sends SQL but does not commit.
- **Lines 38–43:** Create a $100 item referencing the fixture category, add it, and actually commit the fixture transaction. Save generated item/platform IDs, then remove the session to release its read connection. These committed rows live only in the generated schema, not public application tables.
- **Lines 44–46:** Prepare the existing API’s exact five-field valid sale body ($160 price, $10 shipping, ISO date) and construct the Flask test client. No new endpoint or stored status flag is introduced.
- **Lines 47–52:** Define cleanup. Remove scoped sessions, dispose the private pool if creation succeeded, and restore this app’s original engine before namespace deletion. hasattr makes cleanup safe if setup failed before assigning the private engine.
- **Lines 53–55:** On the original engine, use a transaction and bounded local lock wait, then DROP only this test’s generated schema with CASCADE to remove the tables/indexes it just created. This is cleanup of owned disposable fixtures, never a drop/recreate of public application tables. Other cleanup callbacks then dispose the base engine and pop the app context.
- **Lines 56–59:** Start the commit test and hold an independent observer connection open before making the API request. pg_backend_pid identifies its server session, ensuring the pool cannot reuse that checked-out connection for the request.
- **Lines 60–63:** POST through the real sale route. Require HTTP 201 and $34 profit. Compare backend PIDs to verify the observer and API session are different PostgreSQL connections, not just two Python variables for one connection.
- **Lines 64–67:** Query the new sale from the observer and require exact stored $160 price and 10% snapshot. The observer transaction began before the API write, but READ COMMITTED permits its later SELECT to see the committed sale. Check the real item endpoint derives sold status and print the verified COMMIT evidence.
- **Lines 68–74:** Start a writer transaction and issue a parameterized UPDATE on only the fixture item. Require that writer sees its own uncommitted price of 125.00, then explicitly roll back instead of committing.
- **Lines 75–77:** While writer’s connection is still checked out, open an independent observer and require the original 100.00 price. Print the ROLLBACK result; the valid update did not persist.
- **Lines 78–85:** Open two connections and two overlapping explicit transactions. Check SHOW transaction_isolation in each and require read committed. Require distinct pg_backend_pid values, proving genuine independent database sessions.
- **Lines 86–89:** Build a reusable bound item-price SELECT and require reader’s initial 100.00. Writer changes the price to 120.00 without committing. Reader still sees 100.00, demonstrating no dirty read and no need to see the writer’s partial state.
- **Lines 90–93:** Commit writer, repeat the same SELECT inside the still-open reader transaction, and require 120.00. This is a non-repeatable read permitted by READ COMMITTED, not a failing application assertion. Commit reader and print the observed sequence.
- **Lines 94–100:** Start the concurrent-request test. A two-party Barrier waits until both requests have completed validation and reached INSERT. Three Events track T1’s inserted row, T2’s impending attempt, and permission for T1 to finish/commit. Dictionaries/lists collect PIDs, responses, unexpected failures, and actual driver SQLSTATEs.
- **Lines 101–107:** Define the before-execution callback with SQLAlchemy’s six event parameters. Identify the worker by thread name, ignore unrelated SQL, record the actual driver backend PID, and wait for both sale INSERTs to reach this point. Both real validations have completed before either INSERT runs.
- **Lines 108–111:** For T2 only, wait until T1’s INSERT has actually returned. Fail clearly on a timeout; otherwise signal T2 is about to enter its driver INSERT. The subsequent database call, not Python, determines constraint waiting/outcome.
- **Lines 112–117:** The after-execution callback pauses only T1 after its INSERT and before commit. It signals that the row exists uncommitted, then waits for the main test to permit commit. The pause makes a reproducible observed interleaving; it is not production locking logic.
- **Lines 118–121:** Observe real driver errors on T2. getattr reads its SQLSTATE if available. PostgreSQL 23505 means unique_violation. Returning normally leaves ordinary SQLAlchemy/Flask exception handling intact; no error is faked or swallowed here.
- **Lines 122–129:** Each worker creates its own Flask test client/request context, POSTs the same sale payload, and records status/JSON under its label. Catch unexpected Python failures so the main unittest can fail with evidence rather than losing a background-thread exception.
- **Lines 130–134:** Register the three test-only SQLAlchemy listeners, then construct named T1 and T2 threads. args=(label,) is a one-element tuple of arguments passed to request_sale. No session or driver connection is shared across the workers.
- **Lines 135–140:** Start both workers. Wait for T1’s actual INSERT and T2’s attempt, and require their PIDs differ. These signals alone do not yet prove a database wait; the following catalog check supplies that evidence.
- **Lines 141–149:** Set a three-second observation deadline using a monotonic clock. A third independent connection polls pg_blocking_pids with T2’s PID bound separately. Only observing T1 in that returned blocker list counts as success; short sleeps avoid busy spinning.
- **Lines 150–157:** Require PostgreSQL’s actual blocking evidence. In finally, always release T1 to commit, join any started threads with bounded waits, and remove all listeners. This runs even if an earlier assertion fails, preventing a paused transaction or event hook from leaking into later tests.
- **Lines 158–163:** Require both threads ended, no unexpected worker failures occurred, both responses were recorded, T1 returned 201, T2 returned 409, and T2’s original database error was exactly 23505. This distinguishes a real constraint failure after waiting from an ordinary sequential pre-validation rejection.
- **Lines 164–165:** Require the expected safe conflict message and absence of the internal unique-constraint name in the response. The actual existing app.py IntegrityError handler rolls back and produces this generic JSON.
- **Lines 166–170:** From an independent connection count sales for the item and require exactly one. Check health remains usable and the database-backed report still shows $34 profit. Print the verified concurrent schedule summary, not an assumed or simulated success.

### Important implementation reasoning

Ordinary route tests use savepoints inside an uncommitted outer transaction;
those are valuable for safe regression but cannot by themselves prove another
connection sees a real commit. These tests deliberately use real commits in a
private namespace. Restoring/dropping only owned fixtures keeps all application
records and index definitions untouched, which was checked with before/after
fingerprints.

The event callbacks and Barrier/Events only make the test schedule reproducible.
They do not fix a production race, implement database locking, or replace a DBMS
scheduler. Correctness comes from PostgreSQL's existing unique constraint and
its transaction/error handling. No deliberately vulnerable endpoint was added.

The three-second polling deadline and per-test connection timeouts prevent a
broken demonstration from waiting indefinitely. They are not production settings
and do not select a stronger/weaker isolation level.

## 5. Course concept mapping

Slide numbers are one-based PDF pages, matching printed numbers where present.
The relevant lecture materials were reviewed in Phase 0 and the cited transaction
sections were reread for this phase.

| Implementation/decision | Lecture filename | Slides | Concept | Classification |
| --- | --- | --- | --- | --- |
| Existing complete sale request as a unit of work | TransactionsConcurrency_slides (2).pdf | 7–10 | Application-defined transaction, BEGIN/COMMIT/ROLLBACK | APPLICATION OF COURSE CONCEPT |
| Real commit visibility and rollback tests | TransactionsConcurrency_slides (2).pdf | 9–11, 17 | Atomicity, durability, recovery responsibility | APPLICATION OF COURSE CONCEPT |
| Item/platform FKs and unique sale slot | RelationalModel_slides (1).pdf | 24, 26–29 | Candidate/foreign keys and referential integrity | APPLICATION OF COURSE CONCEPT |
| Concurrent sale check-then-act scenario | TransactionsConcurrency_slides (2).pdf | 15, 19–23 | Consistency, interleaved schedules, conflicts | APPLICATION OF COURSE CONCEPT |
| Waiting until another transaction finishes | TransactionsConcurrency_slides (2).pdf | 31–38 | Lock compatibility, waiting, S2PL comparison/costs | APPLICATION OF COURSE CONCEPT |
| Retain verified READ COMMITTED | TransactionsConcurrency_slides (2).pdf | 39–41, 49–54, 56 | Isolation levels and consistency/concurrency tradeoff | APPLICATION OF COURSE CONCEPT |
| Existing object add/commit/rollback adapters | SQLInCode_slides (1).pdf; TransactionsConcurrency_slides (2).pdf | 20–27; 9–11 | ORM operations and SQL transaction boundaries | APPLICATION OF COURSE CONCEPT |
| Thread/Event/Barrier and SQLAlchemy execution listeners | TransactionsConcurrency_slides (2).pdf | 19–23 | Execute a controlled overlapping schedule | NECESSARY EXTENSION |
| PostgreSQL namespace, driver options, cleanup/timeouts | TransactionsConcurrency_slides (2).pdf | 9–11 | Safe verification that permits real independent commits | NECESSARY EXTENSION |
| pg_backend_pid, pg_blocking_pids, SQLSTATE inspection | TransactionsConcurrency_slides (2).pdf | 19, 32–33 | Verify actual independent sessions, waiting, and abort | NECESSARY EXTENSION |
| PostgreSQL MVCC differences from textbook locking | TransactionsConcurrency_slides (2).pdf | 30, 39–54 | Accurate adaptation of the course model to the DBMS | NECESSARY EXTENSION |

These classifications do not claim the exact catalog functions, Python thread
APIs, namespace fixture, or error number were taught on those slides. They are
small verification tools supporting the lecture concepts. No optional extension
was implemented.

### ACID, connected to this application

| Property | Meaning here | Implementation/evidence |
| --- | --- | --- |
| Atomicity | The database part of recording a sale completes or aborts as a unit | Existing session add/commit and app.py rollback handler; explicit valid UPDATE rollback test |
| Consistency | Successful writes preserve stated relational rules | Required item/platform FKs, unique sales.item_id, amount/fee checks, and API validation |
| Isolation | Concurrent operations see only permitted state, with limits determined by isolation level | Two-session READ COMMITTED test; actual competing writes and constraint wait |
| Durability | Committed state persists beyond the writer's transaction under normal PostgreSQL durability configuration | API sale seen by another connection; fsync/on and synchronous_commit/on read from server |

The application programmer chooses meaningful transaction boundaries and validates
business rules. Database constraints enforce the declared relational rules.
PostgreSQL's concurrency control governs visibility/conflicting work; its recovery
system supports atomicity/durability. The tests do not simulate a power failure
or certify backups/disk-failure recovery (lecture slides 17 and 65 distinguish
these responsibilities).

An object stored only in a Python variable is not a saved database row. add()
queues an ORM object; flush sends pending SQL and can obtain generated IDs while
the transaction remains uncommitted; commit flushes as needed and completes the
transaction. rollback undoes uncommitted work and resets a failed session.
The existing route performs one sale INSERT plus necessary reads; it does not
add a redundant stored sold flag to make the transaction seem more complex.

### Transaction schedules and conflict equivalence

The following is a conceptual teaching example, not a newly implemented feature.
Let A and B be two separate inventory records with independent updates.

```text
Serial:
R1(A), W1(A), COMMIT1, R2(B), W2(B), COMMIT2

Interleaved:
R1(A), R2(B), W1(A), W2(B), COMMIT1, COMMIT2
```

A schedule preserves each transaction's own action order (slide 19). Serial runs
one transaction completely before another (21). An interleaved schedule mixes
actions. If it can be converted to a serial order by swapping non-conflicting
operations, it is conflict-equivalent to that serial schedule (23).

Operations on different records are non-conflicting, as are two reads of the same
record. A read/write or write/write pair on the same data item conflicts. In the
example, A/B operations can be moved past one another to reach the serial order,
so it illustrates serializability. Not every interleaving can be transformed that
way. This is not a claim that every READ COMMITTED execution is serializable.
No balance-transfer, automatic increment, or read-modify-write feature was added.

### The actual concurrent-sale schedule observed

Let A denote an item's logical sale slot, enforced by UNIQUE(sales.item_id).
There is no physical sold flag that the application updates.

| Step | T1 | T2 | Observed evidence |
| --- | --- | --- | --- |
| 1 | Read A as unsold; validate | Read A as unsold; validate | Both requests reach the before-INSERT barrier |
| 2 | INSERT sale for A, uncommitted | Wait for T1's INSERT to complete | After-execution event signals T1 inserted |
| 3 | Remain open before COMMIT | Attempt INSERT for A | PostgreSQL reports T1 in pg_blocking_pids(T2) |
| 4 | COMMIT, return 201 | Resume after T1 completes | Main test releases T1 only after observing the wait |
| 5 | Sale remains saved | Unique violation 23505 → ROLLBACK → HTTP 409 | Actual driver error and safe API response checked |
| 6 | | | Independent SELECT finds exactly one sale; report profit is $34 |

This is a genuine check-then-act race between overlapping database transactions,
not merely sequential duplicate requests. T2's INSERT waits while T1 still owns
uncommitted work. Both requests passed the initial availability check; that check
alone is insufficient. The database unique constraint is the final protection.

Do not label this specific case a dirty read or lost update. The tested anomaly
is competing attempts to violate one-sale-per-item consistency. The losing
transaction aborts; it does not commit a duplicate. The observed successful state
is compatible with recording one sale then rejecting the other, but this is not
a proof that all application schedules under READ COMMITTED are serializable.

### Shared/exclusive locks and S2PL: the lecture model

Using the lecture's simplified S/X model (slides 31–33):

| Existing lock | Request S | Request X |
| --- | --- | --- |
| None | Allowed | Allowed |
| S | Allowed | Not allowed |
| X | Not allowed | Not allowed |

A shared lock permits compatible reads; an exclusive lock protects a write from
conflicting access. The DBMS lock manager makes an incompatible requester wait.
Using the lecture's definition, S2PL acquires required locks gradually and keeps
all acquired S/X locks until COMMIT or ABORT; it guarantees conflict
serializability (slide 36). Waiting, lock-management overhead, and reduced
concurrency are costs (38).

PostgreSQL does not implement every ordinary SELECT by acquiring the lecture's
textbook row S lock and holding/waiting exactly as in those diagrams. It uses
MVCC and locking. In our read test, an ordinary SELECT can read the previous
committed version while another transaction holds an uncommitted update. In our
sale test, conflicting inserts really wait for the unique-key outcome. Those
observations illustrate visibility/waiting without claiming PostgreSQL is the
textbook S2PL implementation. No custom lock manager or explicit row-lock API
was introduced.

### Isolation-level comparison and selected level

| Level | Course/standard contrast | PostgreSQL distinction |
| --- | --- | --- |
| READ UNCOMMITTED | Dirty reads are allowed in the general model | PostgreSQL treats it as READ COMMITTED |
| READ COMMITTED | Dirty reads prevented; repeated reads and result sets may change after others commit | Actual current/default level; each statement sees an appropriate committed snapshot |
| REPEATABLE READ | Prevents non-repeatable reads; the standard permits phantoms | PostgreSQL also prevents phantoms at this level, although serialization anomalies remain possible |
| SERIALIZABLE | Strongest guarantee: successful work behaves as if serial | Stricter conflict handling can require abort/retry; it is not simply a claim that PostgreSQL locks every whole table |

The lecture's generic lock-granularity explanation is distinguished from these
DBMS-specific behaviors. No new implementation of the other levels is claimed.

**Decision: retain the verified READ COMMITTED default.** Existing CRUD requests
are short, and the unique constraint protects the required single-sale rule even
when both requests initially see an unsold item. Ordinary readers can continue
seeing committed versions instead of waiting for all writers. Strengthening the
entire application is unnecessary for the demonstrated rule and would introduce
additional abort/retry or coordination concerns without a rubric need.

This level does not prevent every possible multi-user anomaly. In particular,
report rows and totals are separate SELECTs; a concurrent commit between them
can make them reflect different statement snapshots. Full-form concurrent edits
can also overwrite earlier values. A requirement for a single consistent
multi-query reporting snapshot or stronger editing semantics would need its own
justification and approval. No silent isolation change was made.

Supporting DBMS reference (not a replacement for the primary lectures):
https://www.postgresql.org/docs/17/transaction-iso.html

## 6. Equivalent SQL

These are simplified conceptual SQL equivalents, not a literal captured full
transaction transcript. Colon placeholders represent bound values, not string
interpolation or directly runnable bare psql syntax.

### Recording a sale (existing route)

```sql
BEGIN;
SELECT * FROM items WHERE id = :item_id;
SELECT * FROM platforms WHERE id = :platform_id;
SELECT * FROM sales WHERE item_id = :item_id;
-- Validate inputs and choose the saved fee percentage in Python.
INSERT INTO sales
    (item_id, platform_id, sale_price, fee_percentage, shipping_cost, sale_date)
VALUES
    (:item_id, :platform_id, :sale_price, :fee_percentage, :shipping_cost, :sale_date);
COMMIT;
-- On failure: ROLLBACK;
```

The existing unique index/constraint on item_id supports the availability lookup
and enforces the final uniqueness rule. Existing item/platform primary keys serve
related lookups. No extra stock-status UPDATE is needed.

### Explicit rollback test

```sql
BEGIN;
UPDATE items SET purchase_price = :new_price WHERE id = :item_id;
SELECT purchase_price FROM items WHERE id = :item_id;
ROLLBACK;
-- A different connection reads the original 100.00 afterward.
```

UPDATE selects only the fixture's primary key and supplies the new Decimal as a
separate parameter. The writer sees its own 125.00; ROLLBACK undoes it.

### READ COMMITTED controlled interleaving

```text
Writer: BEGIN; SHOW transaction_isolation;
Reader: BEGIN; SHOW transaction_isolation;
Reader: SELECT purchase_price ...;             → 100.00
Writer: UPDATE ... SET purchase_price=120.00;   (not committed)
Reader: SELECT purchase_price ...;             → 100.00
Writer: COMMIT;
Reader: SELECT purchase_price ...;             → 120.00
Reader: COMMIT;
```

These are sequentially issued statements in two OVERLAPPING transactions, a
controlled interleaved schedule. The sale demonstration separately uses two
simultaneous requests and an observed pending database INSERT.

The test actually executes these fixed verification statements with appropriate
separate parameters where needed:

```sql
SHOW transaction_isolation;
SELECT pg_backend_pid();
SELECT pg_blocking_pids(:pid);
```

pg_backend_pid identifies the session; pg_blocking_pids returns the session IDs
currently blocking that PID. It is read-only verification, not a lock request.

## 7. Integration walkthrough

```text
SaleForm values
→ Inventory.saveSale/mutate
→ api.js POST /api/sales
→ Flask validate_sale: item/platform, availability, values, date, saved fee
→ Sale object queued in SQLAlchemy session
→ PostgreSQL INSERT under an actual database transaction
→ UNIQUE/FK/CHECK constraints and database concurrency control
→ COMMIT or IntegrityError → app.py ROLLBACK
→ 201 sale JSON or 409 safe conflict JSON
→ React success/error and refreshed inventory/sales state
```

The new tests enter this flow at the actual Flask request boundary. T1/T2 each
have a separate request/application context, scoped SQLAlchemy session, and
Psycopg connection. They share only an isolated test database namespace. The
same existing production route and error handler run; neither is mocked.

The successful sale's fee/profit serialization remains unchanged. After the
failed concurrent write, the committed sale still exists and the actual report
returns $34; the health endpoint remains usable. The test does not add user
accounts merely to stand in for two clients.

## 8. Testing

Focused command from the workspace root:

```sh
env PYTHONDONTWRITEBYTECODE=1 backend/.venv/bin/python -m unittest discover -s backend/tests -p test_stage3_transactions.py -v
```

The first run passed; the commit test was then strengthened with an explicit
backend-PID check, and the focused suite passed again.

Full regression command (executed inside a before/after fingerprint wrapper):

```sh
env PYTHONDONTWRITEBYTECODE=1 backend/.venv/bin/python -m unittest discover -s backend/tests -v
```

Frontend commands, from frontend:

```sh
npm run lint
npm run build -- --outDir /private/tmp/vendalyt-stage3-phase3-build --emptyOutDir
```

| Check | Expected | Actual |
| --- | --- | --- |
| Focused transaction suite | Four tests pass | 4 passed, 0 failed |
| Full existing/new suite | Thirty-seven tests pass | 37 passed, 0 failed |
| COMMIT | Another session sees API-written sale | Passed, exact price/fee and $34 profit |
| ROLLBACK | Valid uncommitted price change disappears | Passed: 125.00 before rollback, 100.00 stored afterward |
| Independent sessions | Distinct backend PIDs | Passed |
| Dirty-read prevention | Reader does not see uncommitted 120.00 | Passed: saw 100.00 |
| Non-repeatable read | Same reader transaction sees new committed value | Passed: 120.00 after writer COMMIT |
| Genuine concurrent sale wait | T1 appears in pg_blocking_pids(T2) before commit | Passed |
| Failed concurrent write | Actual unique violation and safe API conflict | Passed: 23505 / HTTP 409 |
| Final sale invariant | Exactly one sale for the item | Passed; report still $34 |
| Existing application data/indexes | Before/after definitions/fingerprints equal | Passed |
| Test-schema cleanup | No new test namespaces left | Passed: zero remaining test_tx_ schemas |
| Isolation setting preservation | Server default unchanged | Passed: read committed |
| Frontend lint/build | Pass | Passed with Vite 8.2.2 |

Actual printed demonstration summaries:

```text
COMMIT: API returned 201; an independent connection sees the stored sale.
ROLLBACK: writer saw 125.00; after rollback the stored price remains 100.00.
READ COMMITTED: reader saw 100.00 before writer commit, then 120.00 in the same reader transaction.
CONCURRENT SALES: both passed validation; T2 waited for T1, then received 23505/HTTP 409 after T1 committed; exactly one sale remains.
```

Public application counts remained categories=5, platforms=4, items=7, sales=4.
The wrapper compared the contents of every row, all public index definitions,
existing test-namespace inventory, and default isolation before/after the full
suite. No public/application rows were inserted, edited, or removed by these
demonstrations. The temporary fixture schemas used real commits and were cleaned
up only after connections/threads finished.

No transaction or regression test failures occurred. No browser interaction was rerun in this phase;
React/production routes were unchanged, real Flask request behavior and database
integration were tested, and frontend lint/build passed. This is not a claim that
build output alone constitutes browser testing.

## 9. Professor demonstration

1. Show sales.py validate_sale/create_sale: required reads, one Sale INSERT, and
   commit. Explain why an application-defined unit of work can be meaningful
   without adding a redundant second status write (lecture 7–10).
2. Show models.py Sale.item_id unique=True and its FK/CHECK constraints. Explain
   why checking availability alone races, but the database prevents two sales.
3. Show app.py integrity_error: rollback plus generic 409. It preserves existing
   financial history and does not expose SQL/constraint details to users.
4. Run the focused four-test command. Show the printed observed results rather
   than claiming a sequential duplicate test demonstrates concurrency.
5. Show the concurrent test's before/after events, actual pg_blocking_pids check,
   SQLSTATE 23505 assertion, 201/409 assertions, and final count of one.
6. Explain the observed R(A)/W(A)/COMMIT/ABORT schedule and distinguish it from
   the separate dirty-read/non-repeatable-read test.
7. Show SHOW transaction_isolation assertions in both sessions. Explain why reader
   sees 100 until writer commits, then sees 120 in its same transaction (49–54).
8. Explain the lecture S/X matrix and S2PL (31–38), then explicitly distinguish
   PostgreSQL MVCC. Do not claim READ COMMITTED is serializable or that PostgreSQL
   implements all textbook locking details exactly.
9. Mention fingerprints/isolated namespaces: the demonstration uses its own data
   and leaves existing application rows/indexes intact.

Suggested short explanation:

“Recording a sale is one transaction: read/validate the item and platform, insert
its sale, then commit. The database's unique item key is the final protection if
two requests both see unsold. In the test the second INSERT really waits; after
the first commits it receives a unique violation, and Flask rolls back and
returns 409. READ COMMITTED prevents dirty reads but permits a later SELECT to
see another transaction's newly committed value. PostgreSQL uses MVCC and
locking, so I explain the class S2PL model separately.”

## 10. Issues and limitations

No production transaction changes were needed for the tested rules. READ
COMMITTED remains inherited from PostgreSQL, not hardcoded by this phase.
Changing a server's default could change behavior; the tests deliberately verify
the current level instead of silently overriding it.

The demonstrated protection is the database-enforced single-sale rule plus
existing key/foreign-key/value constraints. It is not a guarantee against all
possible multi-user editing or cross-table business-rule races. Application-only
validation and multiple report queries must be considered separately if stronger
concurrent semantics are required. No global SERIALIZABLE switch, explicit
FOR UPDATE, automatic retry mechanism, or authentication feature was added.

The test-only threading/barrier coordination is verification infrastructure,
not a production lock manager. Timing waits are bounded and actual database
blocking must be observed; if it is not observed, the test fails rather than
reporting unexecuted concurrency evidence.

The cleanup's DROP SCHEMA CASCADE applies only to a newly generated test_tx_UUID
namespace created by that test. Existing public tables are never dropped or
recreated. This extra fixture mechanism is necessary because real independent
transactions cannot see tables/rows hidden in an uncommitted test transaction.

Real commit visibility and rollback were tested, not system crashes, backups,
disk failure, or every browser. The final browser workflow and consolidated
STAGE3_NOTES.md remain Phase 4. No deployment, commit, or push was performed.

## 11. Readiness

Stage 3 Phase 3 is complete. Transactions, independent-connection COMMIT/ROLLBACK,
real simultaneous sale conflicts, current isolation, dirty-read prevention,
non-repeatable reads, cleanup, and regression compatibility are verified.
The lecture models, PostgreSQL distinctions, and limits are explained above.

Stop and wait for approval before Phase 4 (integration testing and documentation),
as required by the user's Stage 3 instructions.
