from flask import Blueprint, current_app, render_template

from app.adapters.base import load_demo_catalog
from app.config import Config
from app.services import LocalDatabaseService

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    """Render the Best Price Predictor homepage and comparison workbench."""
    catalog = load_demo_catalog()
    demo_products = [
        {
            "id": item["id"],
            "product_name": item["product_name"],
            "brand": item["brand"],
            "model": item["model"],
            "category": item["category"],
        }
        for item in catalog.get("products", [])
    ]
    stores = catalog.get("stores", [])
    status = Config.service_status()
    return render_template(
        "index.html",
        demo_products=demo_products,
        stores=stores,
        status=status,
        max_upload_mb=current_app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024),
    )


@main_bp.get("/manage")
def manage_prices():
    """Render the Manage Verified Store Prices page backed by SQLite."""
    db = LocalDatabaseService(current_app.config.get("LOCAL_DB_PATH"))
    return render_template(
        "manage.html",
        stores=db.list_stores(),
        status=Config.service_status(),
    )
