import unittest
from decimal import Decimal

import test_items
from backend.models import Item, Platform, Sale, db


class DemoTests(unittest.TestCase):
    setUp = test_items.InventoryTests.setUp
    tearDown = test_items.InventoryTests.tearDown

    def test_repeatable_demo_preserves_user_changes(self):
        runner = self.app.test_cli_runner()
        self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
        self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
        self.assertEqual(len(db.session.scalars(db.select(Item)).all()), 6)
        self.assertEqual(len(db.session.scalars(db.select(Sale)).all()), 3)
        item = db.session.scalar(db.select(Item).filter_by(name='Vendalyt demo — sneakers'))
        self.assertEqual(item.sale.sale_price, Decimal('160'))
        sale_id = item.sale.id
        item.sale.sale_price = Decimal('200')
        platform = db.session.get(Platform, item.sale.platform_id)
        platform.fee_percentage = Decimal('50')
        db.session.commit()
        self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
        self.assertEqual(db.session.get(Sale, sale_id).sale_price, Decimal('200'))
        self.assertEqual(db.session.get(Sale, sale_id).fee_percentage, Decimal('10'))
        db.session.delete(db.session.get(Sale, sale_id))
        db.session.commit()
        self.assertEqual(runner.invoke(args=['demo-data']).exit_code, 0)
        self.assertIsNone(db.session.get(Item, item.id).sale)
