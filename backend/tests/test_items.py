import json
import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from backend.app import create_app
from backend.models import Category, Item, Platform, Sale, db


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.context = self.app.app_context()
        self.context.push()
        self.engine = db.engine
        self.connection = self.engine.connect()
        self.transaction = self.connection.begin()
        schema = "test_" + uuid4().hex
        self.connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        self.connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
        db.metadata.create_all(self.connection)
        db.engines[None] = self.connection
        db.session.configure(join_transaction_mode="create_savepoint")
        self.category = Category(name="API category")
        db.session.add(self.category)
        db.session.commit()
        self.category_id = self.category.id
        self.client = self.app.test_client()
        self.payload = dict(name="Test sneakers", category_id=self.category_id, purchase_price="100.10", purchase_date="2026-11-01", condition="Used - good")

    def tearDown(self):
        db.session.remove()
        db.session.configure(join_transaction_mode="conditional_savepoint")
        db.engines[None] = self.engine
        self.transaction.rollback()
        self.connection.close()
        self.engine.dispose()
        self.context.pop()

    def test_crud_and_reload(self):
        response = self.client.post("/api/items", json=self.payload)
        self.assertEqual(response.status_code, 201)
        item_id = response.json["id"]
        self.assertEqual(response.json["purchase_price"], "100.10")
        self.assertEqual(response.json["category_name"], "API category")
        self.assertEqual(response.json["status"], "unsold")
        db.session.remove()
        self.assertEqual(db.session.get(Item, item_id).purchase_price, Decimal("100.10"))
        updated = self.payload | dict(name="Edited sneakers", purchase_price="42.25")
        response = self.client.put(f"/api/items/{item_id}", json=updated)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["name"], "Edited sneakers")
        db.session.remove()
        listed = self.client.get("/api/items").json
        self.assertEqual(listed[0]["purchase_price"], "42.25")
        self.assertEqual(listed[0]["purchase_date"], "2026-11-01")
        response = self.client.delete(f"/api/items/{item_id}")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.data, b"")
        db.session.remove()
        self.assertIsNone(db.session.get(Item, item_id))
        self.assertEqual(self.client.get("/api/items").json, [])

    def test_dynamic_categories_and_changed_category(self):
        other = Category(name="A new database category")
        db.session.add(other)
        db.session.commit()
        response = self.client.get("/api/categories")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json[0], {"id": other.id, "name": other.name})
        created = self.client.post("/api/items", json=self.payload).json
        response = self.client.put(f'/api/items/{created["id"]}', json=self.payload | {"category_id": other.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["category_name"], other.name)

    def test_invalid_requests_do_not_write(self):
        invalid = [None, [], "text", {}, self.payload | {"extra": "field"}]
        for field in self.payload:
            invalid.append({key: value for key, value in self.payload.items() if key != field})
        for field, value in (("name", " "), ("name", 3), ("name", "x" * 161), ("condition", None), ("condition", "x" * 81), ("category_id", True), ("category_id", "1"), ("category_id", -1), ("category_id", 2147483647), ("purchase_price", "-1"), ("purchase_price", "NaN"), ("purchase_price", "Infinity"), ("purchase_price", True), ("purchase_price", []), ("purchase_price", "1.001"), ("purchase_price", "100000000"), ("purchase_date", "2026-02-30"), ("purchase_date", "20261101"), ("purchase_date", 123)):
            invalid.append(self.payload | {field: value})
        for payload in invalid:
            with self.subTest(payload=payload):
                response = self.client.post("/api/items", data=json.dumps(payload), content_type="application/json")
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json)
        self.assertEqual(self.client.get("/api/items").json, [])
        response = self.client.post("/api/items", data="{", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json)
        self.assertEqual(self.client.post("/api/items", data="text").status_code, 415)

    def test_invalid_update_and_missing_records(self):
        item_id = self.client.post("/api/items", json=self.payload).json["id"]
        response = self.client.put(f"/api/items/{item_id}", json=self.payload | {"purchase_price": "-1"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/items").json[0]["purchase_price"], "100.10")
        for method in (self.client.put, self.client.delete):
            response = method("/api/items/2147483647", json=self.payload)
            self.assertEqual(response.status_code, 404)
            self.assertIn("error", response.json)
        self.assertEqual(self.client.get("/api/unknown").status_code, 404)

    def test_zero_maximum_and_trimmed_text(self):
        for price in ("0", "99999999.99"):
            response = self.client.post("/api/items", json=self.payload | {"name": "  Example  ", "purchase_price": price})
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json["name"], "Example")
            self.assertEqual(response.json["purchase_price"], format(Decimal(price), ".2f"))

    def test_sold_item_cannot_be_deleted(self):
        item_id = self.client.post("/api/items", json=self.payload).json["id"]
        platform = Platform(name="Test platform", fee_percentage=Decimal("10"))
        db.session.add(platform)
        db.session.flush()
        db.session.add(Sale(item_id=item_id, platform_id=platform.id, sale_price=Decimal("160"), fee_percentage=Decimal("10"), shipping_cost=Decimal("10"), sale_date=date(2026, 11, 2)))
        db.session.commit()
        self.assertEqual(self.client.get("/api/items").json[0]["status"], "sold")
        self.assertEqual(self.client.delete(f"/api/items/{item_id}").status_code, 409)
        self.assertIsNotNone(db.session.get(Item, item_id))

    def test_database_errors_are_safe_and_session_recovers(self):
        for error, status in ((IntegrityError("query", {}, Exception("private detail")), 409), (OperationalError("query", {}, Exception("private detail")), 503)):
            with patch.object(db.session, "commit", side_effect=error):
                response = self.client.post("/api/items", json=self.payload)
            self.assertEqual(response.status_code, status)
            self.assertNotIn("private detail", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/api/items").json, [])
        self.assertEqual(self.client.post("/api/items", json=self.payload).status_code, 201)


if __name__ == "__main__":
    unittest.main()
