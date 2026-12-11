from decimal import Decimal

from flask import Blueprint, abort, jsonify, request
from sqlalchemy import case, func
from sqlalchemy.orm import joinedload

from backend.finance import HUNDRED, money
from backend.models import Category, Item, Platform, Sale, db
from backend.routes.sales import serialize_sale
from backend.validation import date_value, record_id


reports = Blueprint("reports", __name__, url_prefix="/api/reports")
fee_sql = func.round(Sale.sale_price * Sale.fee_percentage / HUNDRED, 2)
profit_sql = Sale.sale_price - Item.purchase_price - fee_sql - Sale.shipping_cost
margin_sql = case((Sale.sale_price == 0, Decimal("0")), else_=func.round(profit_sql / Sale.sale_price * HUNDRED, 2))


def report_conditions():
    allowed = {"platform_id", "category_id", "start_date", "end_date"}
    if set(request.args) - allowed or any(len(request.args.getlist(key)) != 1 for key in request.args):
        abort(400, description="Use only one value each for platform_id, category_id, start_date, and end_date.")
    conditions = []
    for field, column in (("platform_id", Sale.platform_id), ("category_id", Item.category_id)):
        if field in request.args:
            raw = request.args[field]
            if not raw.isascii() or not raw.isdigit() or len(raw) > 10:
                abort(400, description=f"{field} must be a positive integer.")
            conditions.append(column == record_id(int(raw), field))
    start = date_value(request.args["start_date"], "start_date") if "start_date" in request.args else None
    end = date_value(request.args["end_date"], "end_date") if "end_date" in request.args else None
    if start and end and start > end:
        abort(400, description="start_date must be on or before end_date.")
    if start:
        conditions.append(Sale.sale_date >= start)
    if end:
        conditions.append(Sale.sale_date <= end)
    return conditions


def financial_totals(conditions):
    query = db.select(
        func.count(Sale.id).label("sold_items"),
        func.coalesce(func.sum(Sale.sale_price), 0).label("revenue"),
        func.coalesce(func.sum(fee_sql), 0).label("platform_fees"),
        func.coalesce(func.sum(Item.purchase_price), 0).label("purchase_costs"),
        func.coalesce(func.sum(Sale.shipping_cost), 0).label("shipping_costs"),
        func.coalesce(func.sum(profit_sql), 0).label("net_profit"),
        func.coalesce(func.avg(margin_sql), 0).label("average_profit_margin"),
    ).select_from(Sale).join(Item).where(*conditions)
    row = db.session.execute(query).one()._mapping
    result = {key: money(value) for key, value in row.items() if key != "sold_items"}
    result["sold_items"] = row["sold_items"]
    result["profit_margin"] = money(row["net_profit"] / row["revenue"] * HUNDRED if row["revenue"] else Decimal("0"))
    return result


def sales_query(conditions):
    return db.select(Sale).join(Item).where(*conditions).options(
        joinedload(Sale.item).joinedload(Item.category), joinedload(Sale.platform),
    ).order_by(Sale.sale_date.desc(), Sale.id.desc())


@reports.get("/profit")
def profit_report():
    conditions = report_conditions()
    rows = db.session.scalars(sales_query(conditions)).all()
    return jsonify(sales=[serialize_sale(sale) for sale in rows], totals=financial_totals(conditions))


def grouped_profit(model, foreign_key):
    query = db.select(model.id, model.name, func.count(Sale.id).label("sold_items"),
                      func.sum(Sale.sale_price).label("revenue"), func.sum(profit_sql).label("net_profit"))
    query = query.select_from(Sale).join(Item).join(model, model.id == foreign_key).group_by(model.id, model.name).order_by(model.name)
    return [{"id": row.id, "name": row.name, "sold_items": row.sold_items,
             "revenue": money(row.revenue), "net_profit": money(row.net_profit)} for row in db.session.execute(query)]


@reports.get("/summary")
def summary_report():
    totals = financial_totals([])
    inventory = db.session.execute(db.select(
        func.count(Item.id).label("total_items"),
        func.count(Item.id).filter(~Item.sale.has()).label("unsold_items"),
        func.coalesce(func.sum(Item.purchase_price).filter(~Item.sale.has()), 0).label("unsold_inventory_value"),
    )).one()
    totals.update(total_items=inventory.total_items, unsold_items=inventory.unsold_items,
                  unsold_inventory_value=money(inventory.unsold_inventory_value))
    recent = db.session.scalars(sales_query([]).limit(5)).all()
    return jsonify(**totals, recent_sales=[serialize_sale(sale) for sale in recent],
                   by_platform=grouped_profit(Platform, Sale.platform_id), by_category=grouped_profit(Category, Item.category_id))
