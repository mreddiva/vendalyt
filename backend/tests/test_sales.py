import unittest
from decimal import Decimal

import test_items
from backend.models import Platform, Sale, db


class SalesTests(unittest.TestCase):
    setUp = test_items.InventoryTests.setUp
    tearDown = test_items.InventoryTests.tearDown

    def prepare(self):
        item = self.client.post("/api/items", json=self.payload | {"purchase_price": "100.00"}).json
        platform = Platform(name="Sales platform", fee_percentage=Decimal("10"))
        db.session.add(platform)
        db.session.commit()
        return dict(item_id=item["id"], platform_id=platform.id, sale_price="160.00", shipping_cost="10.00", sale_date="2026-11-02")

    def test_crud_finances_and_status(self):
        body = self.prepare()
        response = self.client.post("/api/sales", json=body)
        self.assertEqual(response.status_code, 201)
        sale = response.json
        self.assertEqual((sale["platform_fee"], sale["net_profit"], sale["profit_margin"]), ("16.00", "34.00", "21.25"))
        self.assertEqual(self.client.get("/api/items").json[0]["status"], "sold")
        self.assertEqual(self.client.get("/api/sales").json[0]["item_id"], body["item_id"])
        response = self.client.put(f'/api/sales/{sale["id"]}', json=body | {"sale_price": "200.00"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["net_profit"], "70.00")
        db.session.remove()
        self.assertEqual(db.session.get(Sale, sale["id"]).sale_price, Decimal("200"))
        self.assertEqual(self.client.delete(f'/api/sales/{sale["id"]}').status_code, 204)
        self.assertEqual(self.client.get("/api/sales").json, [])
        self.assertEqual(self.client.get("/api/items").json[0]["status"], "unsold")

    def test_duplicate_and_missing(self):
        body = self.prepare()
        self.assertEqual(self.client.post("/api/sales", json=body).status_code, 201)
        self.assertEqual(self.client.post("/api/sales", json=body).status_code, 409)
        self.assertEqual(self.client.put("/api/sales/2147483647", json=body).status_code, 404)
        self.assertEqual(self.client.delete("/api/sales/2147483647").status_code, 404)

    def test_invalid_sales(self):
        body = self.prepare()
        bad = [{}, body | {"fee_percentage": "10"}]
        for field, value in (("item_id", True), ("platform_id", "1"), ("item_id", 2147483647), ("platform_id", 2147483647), ("sale_price", "-1"), ("sale_price", "NaN"), ("sale_price", "1.001"), ("shipping_cost", "-1"), ("sale_date", "2026-02-30"), ("sale_date", "2026-10-31")):
            bad.append(body | {field: value})
        for value in bad:
            with self.subTest(value=value):
                self.assertEqual(self.client.post("/api/sales", json=value).status_code, 400)
        self.assertEqual(self.client.get("/api/sales").json, [])

    def test_snapshot_and_platform_change(self):
        body = self.prepare()
        sale = self.client.post("/api/sales", json=body).json
        platform = db.session.get(Platform, body["platform_id"])
        platform.fee_percentage = Decimal("30")
        other = Platform(name="Other sales platform", fee_percentage=Decimal("5"))
        db.session.add(other)
        db.session.commit()
        updated = self.client.put(f'/api/sales/{sale["id"]}', json=body).json
        self.assertEqual(updated["fee_percentage"], "10.00")
        updated = self.client.put(f'/api/sales/{sale["id"]}', json=body | {"platform_id": other.id}).json
        self.assertEqual(updated["fee_percentage"], "5.00")
        self.assertEqual(updated["platform_fee"], "8.00")
        lookups = self.client.get("/api/platforms").json
        self.assertEqual(next(row for row in lookups if row["id"] == platform.id)["fee_percentage"], "30.00")

    def test_zero_loss_and_rounding(self):
        body = self.prepare()
        sale = self.client.post("/api/sales", json=body | {"sale_price": "0", "shipping_cost": "0"}).json
        self.assertEqual((sale["net_profit"], sale["profit_margin"]), ("-100.00", "0.00"))
        response = self.client.put(f'/api/sales/{sale["id"]}', json=body | {"sale_price": "0.05", "shipping_cost": "0"})
        self.assertEqual(response.json["platform_fee"], "0.01")
        platform = db.session.get(Platform, body["platform_id"])
        platform.fee_percentage = Decimal("0")
        db.session.commit()
        self.client.delete(f'/api/sales/{sale["id"]}')
        sale = self.client.post("/api/sales", json=body | {"shipping_cost": "0"}).json
        self.assertEqual((sale["platform_fee"], sale["net_profit"]), ("0.00", "60.00"))

    def test_item_identity_and_purchase_date(self):
        body = self.prepare()
        sale = self.client.post("/api/sales", json=body).json
        other = self.client.post("/api/items", json=self.payload).json
        self.assertEqual(self.client.put(f'/api/sales/{sale["id"]}', json=body | {"item_id": other["id"]}).status_code, 400)
        self.assertEqual(self.client.put(f'/api/items/{body["item_id"]}', json=self.payload | {"purchase_date": "2026-11-03"}).status_code, 400)
