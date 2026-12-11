import unittest
from decimal import Decimal

from sqlalchemy import event, text

import test_items
from backend.models import Category, Item, Platform, db


class SecurityTests(unittest.TestCase):
    setUp = test_items.InventoryTests.setUp
    tearDown = test_items.InventoryTests.tearDown

    def sale_payload(self):
        item = self.client.post('/api/items', json=self.payload | {'purchase_price': '100.00'}).json
        platform = Platform(name='Security platform', fee_percentage=Decimal('10.00'))
        db.session.add(platform)
        db.session.commit()
        return dict(item_id=item['id'], platform_id=platform.id, sale_price='160.00',
                    shipping_cost='10.00', sale_date='2026-11-02')

    def test_names_and_conditions_are_literal_strings(self):
        guard = self.client.post('/api/items', json=self.payload | {'name': 'Untouched item'}).json
        names = ("Men's Running Shoes", "X' OR 'Y' = 'Y", "X'; UPDATE items SET condition = 'changed'; --")
        for name in names:
            with self.subTest(name=name):
                response = self.client.post('/api/items', json=self.payload | {'name': name, 'condition': name})
                self.assertEqual(response.status_code, 201)
                item_id = response.json['id']
                self.assertEqual(response.json['name'], name)
                matches = db.session.scalars(db.select(Item).filter_by(name=name)).all()
                self.assertEqual([item.id for item in matches], [item_id])
                response = self.client.put(f'/api/items/{item_id}', json=self.payload | {'name': name + ' updated', 'condition': name})
                self.assertEqual(response.status_code, 200)
                db.session.expire_all()
                self.assertEqual(db.session.get(Item, item_id).name, name + ' updated')
                self.assertEqual(db.session.get(Item, item_id).condition, name)
        listed = self.client.get('/api/items').json
        self.assertEqual(len(listed), 4)
        self.assertEqual(next(item for item in listed if item['id'] == guard['id']), guard)

    def test_driver_receives_sql_and_values_separately(self):
        captured = []
        payload = "X' OR 'Y' = 'Y"

        def capture(connection, cursor, statement, parameters, context, executemany):
            if statement.startswith(('INSERT INTO items', 'UPDATE items')):
                captured.append((statement, dict(parameters)))

        event.listen(self.connection, 'before_cursor_execute', capture)
        try:
            created = self.client.post('/api/items', json=self.payload | {'name': payload})
            self.assertEqual(created.status_code, 201)
            response = self.client.put(f'/api/items/{created.json["id"]}', json=self.payload | {'name': payload + ' updated'})
            self.assertEqual(response.status_code, 200)
        finally:
            event.remove(self.connection, 'before_cursor_execute', capture)
        self.assertEqual(len(captured), 2)
        for (statement, parameters), expected in zip(captured, (payload, payload + ' updated')):
            self.assertNotIn(expected, statement)
            self.assertIn('%(name)s', statement)
            self.assertEqual(parameters['name'], expected)

    def test_invalid_typed_fields_do_not_modify_inventory_or_sales(self):
        body = self.sale_payload()
        before = self.client.get('/api/items').json
        attack = "1 OR 1=1; --"
        for field in ('category_id', 'purchase_price', 'purchase_date'):
            with self.subTest(resource='items', field=field):
                response = self.client.post('/api/items', json=self.payload | {field: attack})
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json)
        for field in ('item_id', 'platform_id', 'sale_price', 'shipping_cost', 'sale_date'):
            with self.subTest(resource='sales', field=field):
                response = self.client.post('/api/sales', json=body | {field: attack})
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json)
        self.assertEqual(self.client.get('/api/items').json, before)
        self.assertEqual(self.client.get('/api/sales').json, [])
        self.assertEqual(self.client.post('/api/sales', json=body).status_code, 201)

    def test_report_filters_cannot_bypass_selection_or_choose_identifiers(self):
        body = self.sale_payload()
        self.assertEqual(self.client.post('/api/sales', json=body).status_code, 201)
        other_category = Category(name='Other security category')
        db.session.add(other_category)
        db.session.commit()
        other = self.client.post('/api/items', json=self.payload | {'name': 'Other item', 'category_id': other_category.id}).json
        self.assertEqual(self.client.post('/api/sales', json=body | {'item_id': other['id']}).status_code, 201)
        baseline = self.client.get('/api/reports/profit', query_string={'category_id': self.category_id}).json
        self.assertEqual([sale['item_id'] for sale in baseline['sales']], [body['item_id']])
        self.assertEqual(baseline['totals']['net_profit'], '34.00')
        attack = "1 OR 1=1; --"
        cases = [{field: attack} for field in ('category_id', 'platform_id', 'start_date', 'end_date')]
        cases += [{'order_by': 'sale_price; DELETE FROM sales; --'}, {'category_id': [self.category_id, attack]}]
        for parameters in cases:
            with self.subTest(parameters=parameters):
                response = self.client.get('/api/reports/profit', query_string=parameters)
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json)
        self.assertEqual(len(self.client.get('/api/sales').json), 2)
        self.assertEqual(self.client.get('/api/reports/profit', query_string={'category_id': self.category_id}).json, baseline)

    def test_existing_driver_prepares_parameterized_orm_query(self):
        literal_name = "X' OR 'Y' = 'Y"
        category = Category(name=literal_name)
        db.session.add(category)
        db.session.commit()
        expected_id = category.id
        threshold = self.connection.connection.driver_connection.prepare_threshold
        self.assertIsInstance(threshold, int, 'Server preparation must be enabled for this course demonstration.')
        query = db.select(Category).filter_by(name=literal_name)
        for _ in range(threshold + 1):
            matches = db.session.scalars(query).all()
            self.assertEqual([row.id for row in matches], [expected_id])
        rows = db.session.execute(text('SELECT name, statement, parameter_types FROM pg_prepared_statements')).mappings().all()
        prepared = [row for row in rows if 'FROM categories' in row['statement'] and 'categories.name = $1' in row['statement']]
        self.assertTrue(prepared, 'Expected a real PostgreSQL server-prepared lookup, not merely a compiled ORM expression.')
        for row in prepared:
            self.assertTrue(row['name'])
            self.assertNotIn(literal_name, row['statement'])
            self.assertEqual(list(row['parameter_types']), ['character varying'])
