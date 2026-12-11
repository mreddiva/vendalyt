from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


class Category(db.Model):
    __tablename__ = "categories"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    __table_args__ = (db.CheckConstraint("length(trim(name)) > 0"),)


class Platform(db.Model):
    __tablename__ = "platforms"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    fee_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    __table_args__ = (
        db.CheckConstraint("length(trim(name)) > 0"),
        db.CheckConstraint("fee_percentage BETWEEN 0 AND 100"),
    )


class Item(db.Model):
    __tablename__ = "items"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False)
    purchase_price = db.Column(db.Numeric(10, 2), nullable=False)
    purchase_date = db.Column(db.Date, nullable=False)
    condition = db.Column(db.String(80), nullable=False)
    category = db.relationship("Category", backref=db.backref("items", passive_deletes="all"))
    sale = db.relationship("Sale", back_populates="item", uselist=False, passive_deletes="all")
    __table_args__ = (
        db.Index("idx_items_category_id", "category_id"),
        db.CheckConstraint("purchase_price >= 0 AND purchase_price <> 'NaN'::numeric"),
        db.CheckConstraint("length(trim(name)) > 0"),
        db.CheckConstraint("length(trim(condition)) > 0"),
    )


class Sale(db.Model):
    __tablename__ = "sales"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("items.id", ondelete="RESTRICT"), unique=True, nullable=False)
    platform_id = db.Column(db.Integer, db.ForeignKey("platforms.id", ondelete="RESTRICT"), nullable=False)
    sale_price = db.Column(db.Numeric(10, 2), nullable=False)
    fee_percentage = db.Column(db.Numeric(5, 2), nullable=False)
    shipping_cost = db.Column(db.Numeric(10, 2), nullable=False)
    sale_date = db.Column(db.Date, nullable=False)
    item = db.relationship("Item", back_populates="sale")
    platform = db.relationship("Platform", backref=db.backref("sales", passive_deletes="all"))
    __table_args__ = (
        db.Index("idx_sales_sale_date", "sale_date"),
        db.Index("idx_sales_platform_date", "platform_id", "sale_date"),
        db.CheckConstraint("sale_price >= 0 AND sale_price <> 'NaN'::numeric"),
        db.CheckConstraint("shipping_cost >= 0 AND shipping_cost <> 'NaN'::numeric"),
        db.CheckConstraint("fee_percentage BETWEEN 0 AND 100"),
    )
