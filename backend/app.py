import os
from pathlib import Path

import click
from dotenv import load_dotenv
from flask import Flask, jsonify
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from backend.models import db


def create_app(config=None):
    load_dotenv(Path(__file__).with_name(".env"))
    app = Flask(__name__)
    app.config.update(SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL"), SQLALCHEMY_TRACK_MODIFICATIONS=False)
    app.config.update(config or {})
    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri or make_url(uri).drivername != "postgresql+psycopg":
        raise RuntimeError("Set DATABASE_URL to a postgresql+psycopg connection URL.")
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True, "connect_args": {"connect_timeout": 5}}
    db.init_app(app)
    from backend.routes.items import items
    from backend.routes.lookups import lookups
    from backend.routes.sales import sales
    from backend.routes.reports import reports
    app.register_blueprint(reports)
    app.register_blueprint(sales)
    app.register_blueprint(items)
    app.register_blueprint(lookups)

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        response.data = app.json.dumps({"error": error.description})
        response.content_type = "application/json"
        return response

    @app.errorhandler(IntegrityError)
    def integrity_error(error):
        db.session.rollback()
        return jsonify(error="The change conflicts with related records. Refresh and try again."), 409

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        db.session.rollback()
        return jsonify(error="The database is unavailable. Please try again."), 503

    @app.get("/api/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="ok", database="connected")
        except SQLAlchemyError:
            db.session.rollback()
            return jsonify(status="unavailable", database="unavailable"), 503

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables without deleting existing records."""
        try:
            db.create_all()
        except SQLAlchemyError:
            raise click.ClickException("Database initialization failed; check your local configuration.") from None
        click.echo("Database tables initialized; existing records preserved.")

    @app.cli.command("seed")
    def seed_command():
        """Insert missing sample records in one transaction."""
        from backend.seed import seed_data
        try:
            seed_data()
        except SQLAlchemyError:
            db.session.rollback()
            raise click.ClickException("Seeding failed; no seed changes were committed.") from None
        click.echo("Sample data ready. Platform fees are illustrative only.")

    @app.cli.command("demo-data")
    def demo_data():
        """Add new representative demo items without rewriting existing records."""
        from backend.seed import seed_data
        from backend.demo import load_demo_data
        try:
            seed_data()
            load_demo_data()
        except SQLAlchemyError:
            db.session.rollback()
            raise click.ClickException("Demo data could not be added; check the database configuration.") from None
        click.echo("Demo data ready. Existing items, sales, and fee snapshots were preserved.")

    return app
