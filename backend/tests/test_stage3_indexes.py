import unittest
from decimal import Decimal
from pathlib import Path

from sqlalchemy import inspect, text

import test_items
from backend.models import Item, Platform, Sale, db


EXPECTED = {
    'idx_items_category_id': ('items', ['category_id']),
    'idx_sales_sale_date': ('sales', ['sale_date']),
    'idx_sales_platform_date': ('sales', ['platform_id', 'sale_date']),
}
SCRIPT = Path(__file__).resolve().parents[1] / 'sql' / 'stage3_indexes.sql'


class IndexTests(unittest.TestCase):
    setUp = test_items.InventoryTests.setUp
    tearDown = test_items.InventoryTests.tearDown

    def declared_indexes(self):
        return {index.name: index for table in (Item.__table__, Sale.__table__) for index in table.indexes}

    def remove_test_indexes(self):
        db.session.remove()
        for index in self.declared_indexes().values():
            index.drop(bind=self.connection)

    def apply_script(self):
        for statement in SCRIPT.read_text().split(';'):
            if statement.strip():
                self.connection.exec_driver_sql(statement)

    def assert_index_definitions(self):
        for name, (table, columns) in EXPECTED.items():
            reflected = {entry['name']: entry for entry in inspect(self.connection).get_indexes(table)}
            self.assertIn(name, reflected)
            self.assertEqual(reflected[name]['column_names'], columns)
            self.assertFalse(reflected[name]['unique'])
            row = self.connection.execute(text('''
                SELECT am.amname, ix.indisvalid, ix.indisready, ix.indisclustered
                FROM pg_index AS ix
                JOIN pg_class AS idx ON idx.oid = ix.indexrelid
                JOIN pg_namespace AS ns ON ns.oid = idx.relnamespace
                JOIN pg_am AS am ON am.oid = idx.relam
                WHERE ns.nspname = current_schema() AND idx.relname = :name
            '''), {'name': name}).one()
            self.assertEqual(tuple(row), ('btree', True, True, False))

    def test_new_schema_has_declared_indexes(self):
        self.assertEqual(set(self.declared_indexes()), set(EXPECTED))
        self.assert_index_definitions()

    def test_existing_schema_script_is_repeatable_and_preserves_data(self):
        created = self.client.post('/api/items', json=self.payload).json
        self.remove_test_indexes()
        before = {entry['name'] for table in ('items', 'sales') for entry in inspect(self.connection).get_indexes(table)}
        constraints = {table: inspect(self.connection).get_foreign_keys(table) for table in ('items', 'sales')}
        self.apply_script()
        self.apply_script()
        self.assert_index_definitions()
        after = {entry['name'] for table in ('items', 'sales') for entry in inspect(self.connection).get_indexes(table)}
        self.assertEqual(after, before | set(EXPECTED))
        for table in constraints:
            self.assertEqual(inspect(self.connection).get_foreign_keys(table), constraints[table])
        item = db.session.get(Item, created['id'])
        self.assertEqual((item.name, item.purchase_price), (self.payload['name'], Decimal('100.10')))
        self.assertEqual(len(self.client.get('/api/items').json), 1)

    def test_filtered_report_is_unchanged_after_install(self):
        item = self.client.post('/api/items', json=self.payload | {'purchase_price': '100.00'}).json
        platform = Platform(name='Index test platform', fee_percentage=Decimal('10.00'))
        db.session.add(platform)
        db.session.commit()
        body = dict(item_id=item['id'], platform_id=platform.id, sale_price='160.00',
                    shipping_cost='10.00', sale_date='2026-11-02')
        self.assertEqual(self.client.post('/api/sales', json=body).status_code, 201)
        self.remove_test_indexes()
        filters = dict(category_id=self.category_id, platform_id=body['platform_id'],
                       start_date='2026-11-02', end_date='2026-11-02')
        response = self.client.get('/api/reports/profit', query_string=filters)
        self.assertEqual(response.status_code, 200)
        before = response.json
        self.assertEqual(before['totals']['net_profit'], '34.00')
        db.session.remove()
        self.apply_script()
        self.assert_index_definitions()
        self.assertEqual(self.client.get('/api/reports/profit', query_string=filters).json, before)
