from datetime import date
from decimal import Decimal

from backend.models import Category, Item, Platform, Sale, db


def load_demo_data():
    examples = (
        ("Vendalyt demo — sneakers", "Sneakers", "100", "eBay", "160", "10", "2026-11-02"),
        ("Vendalyt demo — hoodie", "Clothing", "30", "Depop", "65", "5", "2026-11-03"),
        ("Vendalyt demo — headphones", "Electronics", "80", "eBay", "60", "8", "2026-11-04"),
        ("Vendalyt demo — collectible", "Collectibles", "45", None, None, None, None),
    )
    for name, category_name, purchase, platform_name, price, shipping, sold_on in examples:
        existing = db.session.scalar(db.select(Item).filter_by(name=name))
        if existing is not None:
            continue
        category = db.session.scalar(db.select(Category).filter_by(name=category_name))
        item = Item(name=name, category_id=category.id, purchase_price=Decimal(purchase),
                    purchase_date=date(2026, 11, 1), condition="Used - good")
        db.session.add(item)
        db.session.flush()
        if platform_name:
            platform = db.session.scalar(db.select(Platform).filter_by(name=platform_name))
            db.session.add(Sale(item_id=item.id, platform_id=platform.id,
                                sale_price=Decimal(price), fee_percentage=platform.fee_percentage,
                                shipping_cost=Decimal(shipping), sale_date=date.fromisoformat(sold_on)))
    db.session.commit()
