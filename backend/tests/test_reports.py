import unittest
from decimal import Decimal

import test_items
from backend.models import Category, Platform, db


class ReportTests(unittest.TestCase):
    setUp = test_items.InventoryTests.setUp
    tearDown = test_items.InventoryTests.tearDown

    def prepare(self):
        category = Category(name="Second category")
        a = Platform(name="Platform A", fee_percentage=Decimal("10"))
        b = Platform(name="Platform B", fee_percentage=Decimal("0"))
        db.session.add_all([category, a, b])
        db.session.commit()
        first = self.client.post("/api/items", json=self.payload | {"purchase_price": "100.00"}).json
        second = self.client.post("/api/items", json=self.payload | {"name": "Second", "category_id": category.id, "purchase_price": "20.00"}).json
        self.client.post("/api/items", json=self.payload | {"name": "Unsold", "purchase_price": "50.00"})
        body = dict(item_id=first["id"], platform_id=a.id, sale_price="160", shipping_cost="10", sale_date="2026-11-02")
        sale = self.client.post("/api/sales", json=body).json
        self.client.post("/api/sales", json=dict(item_id=second["id"], platform_id=b.id, sale_price="40", shipping_cost="5", sale_date="2026-11-03"))
        return body, sale, category.id, b.id

    def test_totals_summary_and_no_double_counting(self):
        self.prepare()
        report = self.client.get("/api/reports/profit").json
        totals = report["totals"]
        self.assertEqual((totals["revenue"], totals["platform_fees"], totals["purchase_costs"], totals["shipping_costs"], totals["net_profit"]), ("200.00", "16.00", "120.00", "15.00", "49.00"))
        self.assertEqual((totals["profit_margin"], totals["average_profit_margin"]), ("24.50", "29.38"))
        self.assertEqual(sum(Decimal(sale["net_profit"]) for sale in report["sales"]), Decimal(totals["net_profit"]))
        summary = self.client.get("/api/reports/summary").json
        self.assertEqual((summary["total_items"], summary["sold_items"], summary["unsold_items"], summary["unsold_inventory_value"]), (3, 2, 1, "50.00"))
        self.assertEqual(sum(Decimal(row["net_profit"]) for row in summary["by_platform"]), Decimal("49"))
        self.assertEqual(sum(Decimal(row["net_profit"]) for row in summary["by_category"]), Decimal("49"))
        self.assertEqual(len(summary["recent_sales"]), 2)

    def test_independent_combined_inclusive_and_empty_filters(self):
        body, sale, category, platform = self.prepare()
        for query in (f'platform_id={body["platform_id"]}', f'category_id={self.category_id}', 'start_date=2026-11-02&end_date=2026-11-02', 'end_date=2026-11-02'):
            with self.subTest(query=query):
                self.assertEqual(self.client.get('/api/reports/profit?' + query).json["totals"]["net_profit"], "34.00")
        query = f'platform_id={platform}&category_id={category}&start_date=2026-11-03&end_date=2026-11-03'
        self.assertEqual(self.client.get('/api/reports/profit?' + query).json["totals"]["net_profit"], "15.00")
        self.assertEqual(self.client.get('/api/reports/profit?start_date=2026-11-03').json["totals"]["sold_items"], 1)
        for query in ('start_date=2026-12-01', 'platform_id=2147483647', f'platform_id={platform}&category_id={self.category_id}'):
            report = self.client.get('/api/reports/profit?' + query).json
            self.assertEqual(report["sales"], [])
            self.assertEqual(report["totals"]["net_profit"], "0.00")

    def test_reports_change_after_mutations(self):
        body, sale, _, _ = self.prepare()
        self.client.put(f'/api/sales/{sale["id"]}', json=body | {"sale_price": "200"})
        self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "85.00")
        self.client.put(f'/api/items/{body["item_id"]}', json=self.payload | {"purchase_price": "110.00"})
        self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "75.00")
        self.client.delete(f'/api/sales/{sale["id"]}')
        self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "15.00")
        self.assertEqual(self.client.get('/api/reports/summary').json["unsold_inventory_value"], "160.00")
        self.client.post('/api/sales', json=body)
        self.assertEqual(self.client.get('/api/reports/profit').json["totals"]["net_profit"], "39.00")

    def test_invalid_filters(self):
        for query in ('platform_id=abc', 'category_id=0', 'platform_id=-1', 'start_date=2026-02-30', 'end_date=invalid', 'start_date=2026-11-03&end_date=2026-11-01', 'unknown=1', 'platform_id=1&platform_id=2'):
            with self.subTest(query=query):
                response = self.client.get('/api/reports/profit?' + query)
                self.assertEqual(response.status_code, 400)
                self.assertIn('error', response.json)

    def test_empty_and_rounding_reconciliation(self):
        summary = self.client.get('/api/reports/summary').json
        self.assertEqual((summary['revenue'], summary['profit_margin'], summary['unsold_inventory_value']), ('0.00', '0.00', '0.00'))
        body, sale, _, _ = self.prepare()
        response = self.client.put(f'/api/sales/{sale["id"]}', json=body | {'sale_price': '0.05', 'shipping_cost': '0'})
        report = self.client.get(f'/api/reports/profit?platform_id={body["platform_id"]}').json
        self.assertEqual(report['totals']['platform_fees'], '0.01')
        self.assertEqual(report['totals']['net_profit'], response.json['net_profit'])
        self.assertEqual(report['totals']['profit_margin'], response.json['profit_margin'])
        self.client.put(f'/api/sales/{sale["id"]}', json=body | {'sale_price': '0', 'shipping_cost': '0'})
        report = self.client.get(f'/api/reports/profit?platform_id={body["platform_id"]}').json
        self.assertEqual((report['totals']['profit_margin'], report['totals']['average_profit_margin']), ('0.00', '0.00'))
