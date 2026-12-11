from flask import Blueprint, jsonify

from backend.models import Category, Platform, db


lookups = Blueprint("lookups", __name__, url_prefix="/api")


@lookups.get("/categories")
def list_categories():
    categories = db.session.scalars(db.select(Category).order_by(Category.name)).all()
    return jsonify([{"id": category.id, "name": category.name} for category in categories])


@lookups.get("/platforms")
def list_platforms():
    platforms = db.session.scalars(db.select(Platform).order_by(Platform.name)).all()
    return jsonify([{"id": platform.id, "name": platform.name, "fee_percentage": format(platform.fee_percentage, ".2f")} for platform in platforms])
