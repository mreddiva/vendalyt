from flask import Blueprint, abort, jsonify, request
from sqlalchemy.orm import joinedload

from backend.finance import money, sale_financials
from backend.models import Item, Platform, Sale, db
from backend.validation import date_value, decimal_value, record_id


sales = Blueprint("sales", __name__, url_prefix="/api/sales")
FIELDS = {"item_id", "platform_id", "sale_price", "shipping_cost", "sale_date"}


def serialize_sale(sale):
    return {
        "id": sale.id, "item_id": sale.item_id, "item_name": sale.item.name,
        "category_id": sale.item.category_id, "category_name": sale.item.category.name,
        "platform_id": sale.platform_id, "platform_name": sale.platform.name,
        "purchase_price": money(sale.item.purchase_price), "sale_price": money(sale.sale_price),
        "fee_percentage": money(sale.fee_percentage), "shipping_cost": money(sale.shipping_cost),
        "sale_date": sale.sale_date.isoformat(), **sale_financials(sale),
    }


def validate_sale(data, existing=None):
    if not isinstance(data, dict) or set(data) != FIELDS:
        abort(400, description="Provide exactly item_id, platform_id, sale_price, shipping_cost, and sale_date.")
    item_id = record_id(data["item_id"], "item_id")
    platform_id = record_id(data["platform_id"], "platform_id")
    item = db.session.get(Item, item_id)
    platform = db.session.get(Platform, platform_id)
    if item is None or platform is None:
        abort(400, description="Choose an existing item and platform.")
    if existing and item_id != existing.item_id:
        abort(400, description="A sale's item cannot be changed. Delete the sale to record a different item.")
    if not existing and item.sale is not None:
        abort(409, description="This item already has a sale.")
    sold_on = date_value(data["sale_date"], "sale_date")
    if sold_on < item.purchase_date:
        abort(400, description="sale_date cannot be before the item's purchase date.")
    fee = existing.fee_percentage if existing and platform_id == existing.platform_id else platform.fee_percentage
    return dict(item_id=item_id, platform_id=platform_id, fee_percentage=fee,
                sale_price=decimal_value(data["sale_price"], "sale_price"),
                shipping_cost=decimal_value(data["shipping_cost"], "shipping_cost"), sale_date=sold_on)


def find_sale(sale_id):
    sale = db.session.get(Sale, sale_id)
    if sale is None:
        abort(404, description="Sale not found.")
    return sale


@sales.get("")
def list_sales():
    query = db.select(Sale).options(joinedload(Sale.item).joinedload(Item.category), joinedload(Sale.platform)).order_by(Sale.sale_date.desc(), Sale.id.desc())
    return jsonify([serialize_sale(sale) for sale in db.session.scalars(query).all()])


@sales.post("")
def create_sale():
    sale = Sale(**validate_sale(request.get_json()))
    db.session.add(sale)
    db.session.commit()
    return jsonify(serialize_sale(sale)), 201


@sales.put("/<int:sale_id>")
def update_sale(sale_id):
    sale = find_sale(sale_id)
    values = validate_sale(request.get_json(), sale)
    for field, value in values.items():
        setattr(sale, field, value)
    db.session.commit()
    return jsonify(serialize_sale(sale))


@sales.delete("/<int:sale_id>")
def delete_sale(sale_id):
    db.session.delete(find_sale(sale_id))
    db.session.commit()
    return "", 204
