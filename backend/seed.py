from datetime import date
from decimal import Decimal

from backend.models import Category, Item, Platform, db


def seed_data():
    for name in ("Electronics", "Clothing", "Sneakers", "Collectibles", "Accessories"):
        if db.session.scalar(db.select(Category).filter_by(name=name)) is None:
            db.session.add(Category(name=name))
    for name, fee in (("eBay", "10.00"), ("Poshmark", "20.00"), ("Depop", "10.00"), ("Facebook Marketplace", "0.00")):
        if db.session.scalar(db.select(Platform).filter_by(name=name)) is None:
            db.session.add(Platform(name=name, fee_percentage=Decimal(fee)))
    db.session.flush()
    for name, category_name, price in (("Demo sneakers", "Sneakers", "100.00"), ("Demo headphones", "Electronics", "40.00")):
        category = db.session.scalar(db.select(Category).filter_by(name=category_name))
        if db.session.scalar(db.select(Item).filter_by(name=name, category_id=category.id)) is None:
            db.session.add(Item(name=name, category_id=category.id, purchase_price=Decimal(price), purchase_date=date(2026, 11, 1), condition="Used - good"))
    db.session.commit()
