from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.adapters.base import load_demo_catalog

# Deterministic offsets simulating realistic 30-day Pakistani e-commerce price movement (DEMO ONLY)
_DAY_OFFSETS = (
    (28, 0.045),
    (21, 0.028),
    (14, 0.015),
    (7, 0.008),
    (0, 0.0),
)


def build_demo_price_history(
    *,
    product_id: str | None = None,
    limit: int = 25,
) -> dict[str, Any]:
    """Generate clearly labelled demo price history records from the local demo catalog."""
    catalog = load_demo_catalog()
    products = catalog.get("products", [])
    stores_map = {s["slug"]: s for s in catalog.get("stores", [])}

    selected_products = (
        [p for p in products if p.get("id") == product_id] if product_id else products[:3]
    )
    if product_id and not selected_products:
        return {
            "configured": False,
            "is_demo_data": True,
            "source": "demo_fallback",
            "message": "No demo price history found for the selected product ID.",
            "records": [],
            "series": [],
        }

    now = datetime.now(timezone.utc)
    records: list[dict[str, Any]] = []
    series: list[dict[str, Any]] = []

    for product in selected_products:
        offers = product.get("offers", {})
        # Pick up to 3 stores per product for readable chart series
        for store_idx, (store_slug, offer) in enumerate(offers.items()):
            store_info = stores_map.get(store_slug, {})
            store_name = store_info.get("name", store_slug.title())
            base_price = float(offer["price"])
            delivery_fee = float(offer["delivery_fee"])

            points: list[dict[str, Any]] = []
            for days_ago, pct_delta in _DAY_OFFSETS:
                # Slight deterministic per-store variation so lines don't completely overlap
                store_adjust = (store_idx - 1) * 0.004 * (days_ago / 28)
                price = round((base_price * (1.0 + pct_delta + store_adjust)) / 50) * 50
                total_price = price + delivery_fee
                recorded_at = (now - timedelta(days=days_ago)).isoformat()

                record = {
                    "product_id": product["id"],
                    "product_name": product["product_name"],
                    "brand": product["brand"],
                    "model": product["model"],
                    "store_slug": store_slug,
                    "store_name": store_name,
                    "price": price,
                    "delivery_fee": delivery_fee,
                    "total_price": total_price,
                    "currency": "PKR",
                    "is_demo": True,
                    "recorded_at": recorded_at,
                }
                records.append(record)
                points.append(
                    {
                        "date": (now - timedelta(days=days_ago)).strftime("%b %d"),
                        "total_price": total_price,
                    }
                )

            series.append(
                {
                    "product_id": product["id"],
                    "product_name": product["product_name"],
                    "store_slug": store_slug,
                    "store_name": store_name,
                    "color": store_info.get("badge_color", "#0d6efd"),
                    "points": points,
                }
            )

    records.sort(key=lambda r: (r["recorded_at"], -r["total_price"]), reverse=True)
    return {
        "configured": False,
        "is_demo_data": True,
        "source": "demo_fallback",
        "message": (
            "DEMO HISTORY: Supabase is not connected yet, so simulated 30-day "
            "price snapshots are shown for demonstration."
        ),
        "records": records[:limit],
        "series": series,
    }
