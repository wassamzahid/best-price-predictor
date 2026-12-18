from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "demo_catalog.json"


@dataclass(slots=True)
class ProductOffer:
    """Normalized product offer returned by any store adapter."""

    store_slug: str
    store_name: str
    store_url: str
    product_title: str
    price: float
    delivery_fee: float
    total_price: float
    currency: str
    product_url: str
    delivery_estimate: str
    in_stock: bool
    is_demo: bool
    data_source: str
    badge_color: str = "#0d6efd"
    is_best_price: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@lru_cache(maxsize=1)
def load_demo_catalog() -> dict[str, Any]:
    """Load the local demo catalog JSON once and cache it in memory."""
    with DATA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def find_demo_product_record(
    query: str = "",
    product_id: str | None = None,
    brand: str = "",
    model: str = "",
    category: str = "",
) -> dict[str, Any] | None:
    """Find the closest matching product entry in the demo catalog."""
    catalog = load_demo_catalog()
    products = catalog.get("products", [])

    if product_id:
        for product in products:
            if product.get("id") == product_id:
                return product

    search_terms = " ".join(
        part.strip().lower() for part in (query, brand, model, category) if part
    )
    if not search_terms:
        return None

    best_match = None
    best_score = 0

    for product in products:
        score = 0
        name_lower = product.get("product_name", "").lower()
        brand_lower = product.get("brand", "").lower()
        model_lower = product.get("model", "").lower()
        cat_lower = product.get("category", "").lower()
        keywords = [kw.lower() for kw in product.get("keywords", [])]

        for token in search_terms.split():
            if len(token) < 2:
                continue
            if token in name_lower:
                score += 4
            if token in model_lower:
                score += 5
            if token == brand_lower:
                score += 4
            if token in cat_lower:
                score += 2
            if token in keywords:
                score += 3

        if score > best_score:
            best_score = score
            best_match = product

    return best_match if best_score > 0 else None


class LiveApiNotConfiguredError(RuntimeError):
    """Raised when live mode is requested for a store without authorized credentials."""


class BaseStoreAdapter(ABC):
    """Abstract base class for Pakistani e-commerce platform adapters."""

    store_slug: str = ""
    store_name: str = ""
    store_url: str = ""
    badge_color: str = "#0d6efd"
    live_api_env_var: str = ""

    def has_live_credentials(self) -> bool:
        """Return True only when an authorized live API credential is present."""
        if not self.live_api_env_var:
            return False
        return bool(os.getenv(self.live_api_env_var, "").strip())

    def search(
        self,
        query: str,
        *,
        use_live: bool = False,
        product_id: str | None = None,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        """Query either authorized live API or clearly-labelled demo catalog."""
        if use_live:
            if not self.has_live_credentials():
                raise LiveApiNotConfiguredError(
                    f"Authorized live API credentials ({self.live_api_env_var}) "
                    f"are not configured for {self.store_name}."
                )
            return self.search_live(query=query, brand=brand, model=model, category=category)

        return self.search_demo(
            query=query,
            product_id=product_id,
            brand=brand,
            model=model,
            category=category,
        )

    def search_demo(
        self,
        *,
        query: str = "",
        product_id: str | None = None,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        """Return clearly-labelled simulated offer from the local demo catalog."""
        record = find_demo_product_record(
            query=query,
            product_id=product_id,
            brand=brand,
            model=model,
            category=category,
        )
        if not record:
            return None

        raw_offer = record.get("offers", {}).get(self.store_slug)
        if not raw_offer:
            return None

        price = float(raw_offer["price"])
        delivery_fee = float(raw_offer["delivery_fee"])
        return ProductOffer(
            store_slug=self.store_slug,
            store_name=self.store_name,
            store_url=self.store_url,
            product_title=raw_offer["title"],
            price=price,
            delivery_fee=delivery_fee,
            total_price=price + delivery_fee,
            currency="PKR",
            product_url=raw_offer["product_url"],
            delivery_estimate=raw_offer.get("delivery_estimate", "2-5 business days"),
            in_stock=bool(raw_offer.get("in_stock", True)),
            is_demo=True,
            data_source="Demo Catalog (Simulated - Not Live Prices)",
            badge_color=self.badge_color,
        )

    @abstractmethod
    def search_live(
        self,
        *,
        query: str,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        """Execute an authorized live API request for this store."""
