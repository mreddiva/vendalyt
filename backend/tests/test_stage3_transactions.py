import threading
import time
import unittest
from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import create_engine, event, func, text, update
from sqlalchemy.schema import CreateSchema, DropSchema

from backend.app import create_app
from backend.models import Category, Item, Platform, Sale, db


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True})
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        self.base_engine = db.engine
        self.addCleanup(self.base_engine.dispose)
        self.schema = 'test_tx_' + uuid4().hex
        with self.base_engine.begin() as connection:
            connection.execute(CreateSchema(self.schema))
            connection.execute(text(f'SET LOCAL search_path TO "{self.schema}"'))
            db.metadata.create_all(connection)
        self.addCleanup(self.remove_schema)
        self.engine = create_engine(self.base_engine.url, connect_args={
            'options': f'-c search_path={self.schema} -c statement_timeout=10000 -c lock_timeout=8000',
            'connect_timeout': 5,
        })
        db.engines[None] = self.engine
        category = Category(name='Transaction category')
        platform = Platform(name='Transaction platform', fee_percentage=Decimal('10.00'))
        db.session.add_all([category, platform])
        db.session.flush()
        item = Item(name='Transaction item', category_id=category.id, purchase_price=Decimal('100.00'),
                    purchase_date=date(2026, 11, 1), condition='Good')
        db.session.add(item)
        db.session.commit()
        self.item_id, self.platform_id = item.id, platform.id
        db.session.remove()
        self.body = dict(item_id=self.item_id, platform_id=self.platform_id, sale_price='160.00',
                         shipping_cost='10.00', sale_date='2026-11-02')
        self.client = self.app.test_client()

    def remove_schema(self):
        db.session.remove()
        if hasattr(self, 'engine'):
            self.engine.dispose()
        db.engines[None] = self.base_engine
        with self.base_engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(DropSchema(self.schema, cascade=True))

    def test_api_commit_is_visible_on_another_connection(self):
        with self.engine.connect() as observer:
            observer_pid = observer.scalar(text('SELECT pg_backend_pid()'))
            response = self.client.post('/api/sales', json=self.body)
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json['net_profit'], '34.00')
            self.assertNotEqual(observer_pid, db.session.scalar(text('SELECT pg_backend_pid()')))
            stored = observer.execute(db.select(Sale.sale_price, Sale.fee_percentage).where(Sale.id == response.json['id'])).one()
            self.assertEqual(tuple(stored), (Decimal('160.00'), Decimal('10.00')))
        self.assertEqual(self.client.get('/api/items').json[0]['status'], 'sold')
        print('\nCOMMIT: API returned 201; an independent connection sees the stored sale.')

    def test_rollback_undoes_a_valid_update(self):
        with self.engine.connect() as writer:
            transaction = writer.begin()
            writer.execute(update(Item).where(Item.id == self.item_id).values(purchase_price=Decimal('125.00')))
            self.assertEqual(writer.scalar(db.select(Item.purchase_price).where(Item.id == self.item_id)), Decimal('125.00'))
            transaction.rollback()
            with self.engine.connect() as observer:
                self.assertEqual(observer.scalar(db.select(Item.purchase_price).where(Item.id == self.item_id)), Decimal('100.00'))
        print('\nROLLBACK: writer saw 125.00; after rollback the stored price remains 100.00.')

    def test_read_committed_hides_uncommitted_and_allows_changed_read(self):
        with self.engine.connect() as writer, self.engine.connect() as reader:
            writer_transaction = writer.begin()
            reader_transaction = reader.begin()
            for connection in (writer, reader):
                self.assertEqual(connection.scalar(text('SHOW transaction_isolation')), 'read committed')
            self.assertNotEqual(writer.scalar(text('SELECT pg_backend_pid()')), reader.scalar(text('SELECT pg_backend_pid()')))
            price = db.select(Item.purchase_price).where(Item.id == self.item_id)
            self.assertEqual(reader.scalar(price), Decimal('100.00'))
            writer.execute(update(Item).where(Item.id == self.item_id).values(purchase_price=Decimal('120.00')))
            self.assertEqual(reader.scalar(price), Decimal('100.00'))
            writer_transaction.commit()
            self.assertEqual(reader.scalar(price), Decimal('120.00'))
            reader_transaction.commit()
        print('\nREAD COMMITTED: reader saw 100.00 before writer commit, then 120.00 in the same reader transaction.')

    def test_concurrent_sale_requests_wait_then_one_rolls_back(self):
        checked = threading.Barrier(2)
        inserted = threading.Event()
        attempting = threading.Event()
        release = threading.Event()
        pids, results, failures, sqlstates = {}, {}, [], []

        def before(connection, cursor, statement, parameters, context, executemany):
            label = threading.current_thread().name
            if label not in ('T1', 'T2') or not statement.startswith('INSERT INTO sales'):
                return
            pids[label] = cursor.connection.info.backend_pid
            checked.wait(timeout=5)
            if label == 'T2':
                if not inserted.wait(timeout=5):
                    raise AssertionError('T1 did not insert in time.')
                attempting.set()

        def after(connection, cursor, statement, parameters, context, executemany):
            if threading.current_thread().name == 'T1' and statement.startswith('INSERT INTO sales'):
                inserted.set()
                if not release.wait(timeout=5):
                    raise AssertionError('T1 was not released to commit.')

        def database_error(context):
            if threading.current_thread().name == 'T2':
                sqlstates.append(getattr(context.original_exception, 'sqlstate', None))

        def request_sale(label):
            try:
                with self.app.test_client() as client:
                    response = client.post('/api/sales', json=self.body)
                    results[label] = (response.status_code, response.json)
            except Exception as error:
                failures.append((label, repr(error)))

        listeners = [('before_cursor_execute', before), ('after_cursor_execute', after), ('handle_error', database_error)]
        for name, callback in listeners:
            event.listen(self.engine, name, callback)
        threads = [threading.Thread(target=request_sale, args=(label,), name=label) for label in ('T1', 'T2')]
        try:
            for thread in threads:
                thread.start()
            self.assertTrue(inserted.wait(timeout=5), 'T1 must insert before the observation.')
            self.assertTrue(attempting.wait(timeout=5), 'T2 must attempt its insert before T1 commits.')
            self.assertNotEqual(pids['T1'], pids['T2'])
            blocked = False
            deadline = time.monotonic() + 3
            with self.engine.connect() as observer:
                while time.monotonic() < deadline:
                    blockers = observer.scalar(text('SELECT pg_blocking_pids(:pid)'), {'pid': pids['T2']})
                    if pids['T1'] in blockers:
                        blocked = True
                        break
                    time.sleep(0.02)
            self.assertTrue(blocked, 'PostgreSQL must actually show T2 waiting for T1.')
        finally:
            release.set()
            for thread in threads:
                if thread.ident is not None:
                    thread.join(timeout=12)
            for name, callback in listeners:
                event.remove(self.engine, name, callback)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(failures, [])
        self.assertEqual(set(results), {'T1', 'T2'})
        self.assertEqual(results['T1'][0], 201)
        self.assertEqual(results['T2'][0], 409)
        self.assertEqual(sqlstates, ['23505'])
        self.assertIn('conflicts', results['T2'][1]['error'])
        self.assertNotIn('sales_item_id_key', results['T2'][1]['error'])
        with self.engine.connect() as observer:
            self.assertEqual(observer.scalar(db.select(func.count()).select_from(Sale).where(Sale.item_id == self.item_id)), 1)
        self.assertEqual(self.client.get('/api/health').status_code, 200)
        self.assertEqual(self.client.get('/api/reports/profit').json['totals']['net_profit'], '34.00')
        print('\nCONCURRENT SALES: both passed validation; T2 waited for T1, then received 23505/HTTP 409 after T1 committed; exactly one sale remains.')
