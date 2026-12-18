from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from app.services.search_service import ComparisonSummary


class SupabaseService:
    """Handles persistence of products, stores, and price history in Supabase."""

    def __init__(self, url: str = "", key: str = "") -> None:
        self.url = url.strip() or os.getenv("SUPABASE_URL", "").strip()
        self.key = key.strip() or os.getenv("SUPABASE_KEY", "").strip()
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.url and self.key)

    def _get_client(self):
        if not self.is_configured:
            return None
        if self._client is None:
            from supabase import create_client

            self._client = create_client(self.url, self.key)
        return self._client

    def record_comparison(self, summary: ComparisonSummary) -> dict[str, Any]:
        """Store recognized product, store metadata, and price snapshot in Supabase."""
        if not self.is_configured:
            return {
                "persisted": False,
                "reason": "Supabase not configured (SUPABASE_URL / SUPABASE_KEY unset).",
            }

        try:
            client = self._get_client()
            product = summary.product

            product_payload = {
                "name": product.product_name,
                "brand": product.brand,
                "model": product.model,
                "category": product.category,
                "specifications": product.specifications,
            }
            product_res = (
                client.table("products")
                .upsert(product_payload, on_conflict="name,model")
                .execute()
            )
            product_row = (product_res.data or [{}])[0]
            product_id = product_row.get("id")

            now_iso = datetime.now(timezone.utc).isoformat()
            inserted_history = 0

            for offer in summary.offers:
                store_res = (
                    client.table("stores")
                    .upsert(
                        {
                            "slug": offer.store_slug,
                            "name": offer.store_name,
                            "website_url": offer.store_url,
                        },
                        on_conflict="slug",
                    )
                    .execute()
                )
                store_row = (store_res.data or [{}])[0]
                store_id = store_row.get("id")

                if product_id and store_id:
                    client.table("price_history").insert(
                        {
                            "product_id": product_id,
                            "store_id": store_id,
                            "price": offer.price,
                            "delivery_fee": offer.delivery_fee,
                            "total_price": offer.total_price,
                            "currency": offer.currency,
                            "product_url": offer.product_url,
                            "is_demo": offer.is_demo,
                            "recorded_at": now_iso,
                        }
                    ).execute()
                    inserted_history += 1

            return {
                "persisted": True,
                "product_id": product_id,
                "history_records": inserted_history,
            }
        except Exception as exc:  # noqa: BLE001 - DB failure should not break comparison UX
            return {
                "persisted": False,
                "reason": f"Supabase persistence skipped: {exc}",
            }

    def fetch_recent_history(self, limit: int = 10) -> dict[str, Any]:
        """Fetch recent price history entries if Supabase is configured."""
        if not self.is_configured:
            return {
                "configured": False,
                "records": [],
                "message": "Connect Supabase in .env to enable persistent price history.",
            }

        try:
            client = self._get_client()
            res = (
                client.table("price_history")
                .select(
                    "id, price, delivery_fee, total_price, currency, is_demo, recorded_at, "
                    "products(name, brand, model), stores(name, slug)"
                )
                .order("recorded_at", desc=True)
                .limit(limit)
                .execute()
            )
            return {"configured": True, "records": res.data or []}
        except Exception as exc:  # noqa: BLE001
            return {"configured": True, "records": [], "error": str(exc)}
