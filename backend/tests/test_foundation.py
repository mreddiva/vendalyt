import unittest
from datetime import date
from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from backend.app import create_app
from backend.models import Category, Item, Platform, Sale, db


class FoundationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True})
        cls.context = cls.app.app_context()
        cls.context.push()

    @classmethod
    def tearDownClass(cls):
        db.session.remove()
        cls.context.pop()

    def setUp(self):
        self.connection = db.engine.connect()
        self.transaction = self.connection.begin()
        schema = "test_" + uuid4().hex
        self.connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        self.connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
        db.metadata.create_all(self.connection)
        self.session = Session(self.connection)
        self.category = Category(name="Test category")
        self.platform = Platform(name="Test platform", fee_percentage=Decimal("10.00"))
        self.session.add_all([self.category, self.platform])
        self.session.flush()
        self.item = Item(name="Test item", category=self.category, purchase_price=Decimal("100.00"), purchase_date=date(2026, 11, 1), condition="Good")
        self.session.add(self.item)
        self.session.flush()

    def tearDown(self):
        self.session.close()
        self.transaction.rollback()
        self.connection.close()

    def sale(self, **changes):
        values = dict(item_id=self.item.id, platform_id=self.platform.id, sale_price=Decimal("160.00"), fee_percentage=Decimal("10.00"), shipping_cost=Decimal("10.00"), sale_date=date(2026, 11, 2))
        return Sale(**(values | changes))

    def reject(self, record):
        with self.assertRaises(IntegrityError):
            with self.session.begin_nested():
                self.session.add(record)
                self.session.flush()

    def test_tables_types_and_relationships(self):
        self.assertEqual(set(inspect(self.connection).get_table_names()), {"categories", "platforms", "items", "sales"})
        self.assertEqual(self.item.purchase_price, Decimal("100.00"))
        self.assertIsNone(self.item.sale)
        sale = self.sale()
        self.session.add(sale)
        self.session.flush()
        self.session.expire_all()
        self.assertEqual(self.item.sale.id, sale.id)
        self.assertEqual(sale.item.category.name, "Test category")
        self.assertEqual(sale.platform.name, "Test platform")
        self.assertEqual(inspect(self.connection).get_columns("sales")[3]["type"].scale, 2)

    def test_unique_and_foreign_keys(self):
        self.reject(Category(name="Test category"))
        self.reject(self.sale(item_id=2147483647))
        self.reject(self.sale(platform_id=2147483647))
        self.session.add(self.sale())
        self.session.flush()
        self.reject(self.sale())

    def test_invalid_values(self):
        for changes in ({"sale_price": Decimal("-1")}, {"shipping_cost": Decimal("-1")}, {"fee_percentage": Decimal("101")}, {"fee_percentage": Decimal("-1")}, {"sale_price": Decimal("NaN")}, {"sale_date": None}):
            with self.subTest(changes=changes):
                self.reject(self.sale(**changes))
        self.reject(Platform(name="Bad", fee_percentage=Decimal("101")))
        self.reject(Category(name="  "))
        for changes in ({"purchase_price": Decimal("-1")}, {"category_id": 2147483647}, {"name": ""}, {"condition": " "}, {"purchase_date": None}):
            values = dict(name="Bad item", category_id=self.category.id, purchase_price=Decimal("1"), purchase_date=date(2026, 11, 1), condition="Good")
            self.reject(Item(**(values | changes)))

    def test_history_and_restricted_deletion(self):
        sale = self.sale()
        self.session.add(sale)
        self.session.flush()
        self.platform.fee_percentage = Decimal("20.00")
        self.session.flush()
        self.session.refresh(sale)
        self.assertEqual(sale.fee_percentage, Decimal("10.00"))
        for record in (self.item, self.category, self.platform):
            with self.assertRaises(IntegrityError):
                with self.session.begin_nested():
                    self.session.delete(record)
                    self.session.flush()
        self.session.delete(sale)
        self.session.flush()
        self.session.expire_all()
        self.assertIsNone(self.item.sale)

    def test_health_and_failure_response(self):
        client = self.app.test_client()
        response = client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "ok", "database": "connected"})
        with patch.object(db.session, "execute", side_effect=OperationalError("query", {}, Exception("private detail"))):
            response = client.get("/api/health")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private detail", response.get_data(as_text=True))

    def test_configuration(self):
        self.assertEqual(db.engine.dialect.name, "postgresql")
        with self.assertRaises(RuntimeError):
            create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://"})


if __name__ == "__main__":
    unittest.main()
