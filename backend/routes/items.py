import re
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, jsonify, request
from sqlalchemy.orm import joinedload

from backend.models import Category, Item, db


items = Blueprint("items", __name__, url_prefix="/api/items")
FIELDS = {"name", "category_id", "purchase_price", "purchase_date", "condition"}


def validate_item(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        abort(400, description="Provide exactly name, category_id, purchase_price, purchase_date, and condition.")
    values = {}
    for field, limit in (("name", 160), ("condition", 80)):
        value = data[field]
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            abort(400, description=f"{field} must be nonblank text of at most {limit} characters.")
        values[field] = value.strip()
    category_id = data["category_id"]
    if type(category_id) is not int or not 1 <= category_id <= 2147483647:
        abort(400, description="category_id must be a positive integer.")
    if db.session.get(Category, category_id) is None:
        abort(400, description="Choose an existing category.")
    values["category_id"] = category_id
    try:
        raw_price = data["purchase_price"]
        if isinstance(raw_price, bool) or not isinstance(raw_price, (str, int, float)):
            raise ValueError
        price = Decimal(str(raw_price))
        if not price.is_finite() or not 0 <= price <= Decimal("99999999.99") or price.as_tuple().exponent < -2:
            raise ValueError
        values["purchase_price"] = price.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        abort(400, description="purchase_price must be between 0 and 99999999.99 with at most two decimal places.")
    raw_date = data["purchase_date"]
    if not isinstance(raw_date, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_date):
        abort(400, description="purchase_date must use YYYY-MM-DD.")
    try:
        values["purchase_date"] = date.fromisoformat(raw_date)
    except ValueError:
        abort(400, description="purchase_date must be a valid calendar date.")
    return values


def serialize_item(item):
    return {
        "id": item.id,
        "name": item.name,
        "category_id": item.category_id,
        "category_name": item.category.name,
        "purchase_price": format(item.purchase_price, ".2f"),
        "purchase_date": item.purchase_date.isoformat(),
        "condition": item.condition,
        "status": "sold" if item.sale is not None else "unsold",
    }


def find_item(item_id):
    item = db.session.get(Item, item_id)
    if item is None:
        abort(404, description="Inventory item not found.")
    return item


@items.get("")
def list_items():
    query = db.select(Item).options(joinedload(Item.category), joinedload(Item.sale)).order_by(Item.id.desc())
    return jsonify([serialize_item(item) for item in db.session.scalars(query).all()])


@items.post("")
def create_item():
    item = Item(**validate_item(request.get_json()))
    db.session.add(item)
    db.session.commit()
    return jsonify(serialize_item(item)), 201


@items.put("/<int:item_id>")
def update_item(item_id):
    item = find_item(item_id)
    values = validate_item(request.get_json())
    if item.sale is not None and values["purchase_date"] > item.sale.sale_date:
        abort(400, description="purchase_date cannot be after the existing sale date.")
    for field, value in values.items():
        setattr(item, field, value)
    db.session.commit()
    return jsonify(serialize_item(item))


@items.delete("/<int:item_id>")
def delete_item(item_id):
    item = find_item(item_id)
    if item.sale is not None:
        abort(409, description="This item has a sale. Delete its sale before deleting the item.")
    db.session.delete(item)
    db.session.commit()
    return "", 204
