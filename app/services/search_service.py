from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import quote_plus

from app.adapters import LiveApiNotConfiguredError, ProductOffer, get_registered_adapters
from app.services.local_db_service import LocalDatabaseService
from app.services.vision_service import RecognizedProduct


_STORE_SEARCH_TEMPLATES = (
    ("daraz", "Daraz.pk", "https://www.daraz.pk/catalog/?q={q}", "#f85606"),
    ("priceoye", "PriceOye.pk", "https://priceoye.pk/search?q={q}", "#0d6efd"),
    ("telemart", "Telemart.pk", "https://www.telemart.pk/search?q={q}", "#1d4ed8"),
    ("homeshopping", "HomeShopping.pk", "https://homeshopping.pk/search.php?search_query={q}", "#0284c7"),
    ("shophive", "Shophive.com", "https://www.shophive.com/catalogsearch/result/?q={q}", "#0369a1"),
)


_NOISE_QUERY_WORDS = {
    "unbranded",
    "generic",
    "unknown",
    "not",
    "visible",
    "smartphone",
    "mobile",
    "official",
    "warranty",
    "pta",
    "approved",
}


def build_accurate_search_query(product: RecognizedProduct) -> str:
    """Build the cleanest exact Pakistani e-commerce query for a phone or tech item."""
    if product.search_keywords:
        first_kw = product.search_keywords[0].strip()
        if first_kw and first_kw.lower() not in {"unknown", "generic"}:
            return first_kw

    parts: list[str] = []
    if product.is_branded and product.brand.lower() not in _NOISE_QUERY_WORDS:
        parts.append(product.brand.strip())
    if product.model and product.model.lower() not in _NOISE_QUERY_WORDS:
        if not parts or product.model.lower() not in parts[0].lower():
            parts.append(product.model.strip())
    if product.variant and product.variant.lower() not in {"not visible", "standard", "unknown"}:
        if not any(product.variant.lower() in p.lower() for p in parts):
            parts.append(product.variant.replace("/", " ").strip())

    if parts:
        return " ".join(parts)

    clean_name = product.product_name.strip()
    if clean_name and clean_name.lower() not in {"unknown", "unidentified product"}:
        return clean_name
    return product.category if product.category.lower() != "unknown" else "electronics"


def build_store_search_links(product: RecognizedProduct) -> list[dict[str, str]]:
    """Build accurate direct search URLs on Pakistani tech stores."""
    query = build_accurate_search_query(product)
    encoded = quote_plus(query)
    return [
        {
            "store_slug": slug,
            "store_name": name,
            "badge_color": color,
            "search_query": query,
            "search_url": template.format(q=encoded),
        }
        for slug, name, template, color in _STORE_SEARCH_TEMPLATES
    ]


@dataclass(slots=True)
class ComparisonSummary:
    """Aggregated price comparison result across Pakistani shopping platforms."""

    product: RecognizedProduct
    offers: list[ProductOffer]
    best_offer: ProductOffer | None
    highest_total_price: float | None
    savings_vs_highest: float
    is_demo_data: bool
    notice: str
    adapter_errors: list[dict[str, str]]
    store_search_links: list[dict[str, str]] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "product": self.product.to_dict(),
            "offers": [offer.to_dict() for offer in self.offers],
            "best_offer": self.best_offer.to_dict() if self.best_offer else None,
            "highest_total_price": self.highest_total_price,
            "savings_vs_highest": self.savings_vs_highest,
            "is_demo_data": self.is_demo_data,
            "notice": self.notice,
            "adapter_errors": self.adapter_errors,
            "store_search_links": self.store_search_links or [],
            "total_stores_checked": len(self.offers) + len(self.adapter_errors),
        }


class ProductSearchService:
    """Queries modular store adapters and ranks offers by total landed cost."""

    def __init__(
        self,
        use_live_apis: bool = False,
        local_db: LocalDatabaseService | None = None,
    ) -> None:
        self.use_live_apis = use_live_apis
        self.local_db = local_db
        self.adapters = get_registered_adapters()

    def compare_prices(self, product: RecognizedProduct) -> ComparisonSummary:
        """Check verified local DB offers first, then query modular store adapters."""
        offers: list[ProductOffer] = []
        adapter_errors: list[dict[str, str]] = []
        used_verified_db = False

        if self.local_db is not None and not product.matched_demo_id:
            db_offers = self.local_db.find_matching_offers(
                query=product.product_name,
                brand=product.brand,
                model=product.model,
                category=product.category,
                search_keywords=product.search_keywords,
                variant=product.variant,
            )
            if db_offers:
                offers = db_offers
                used_verified_db = True

        if not used_verified_db:
            search_query = " ".join(
                part
                for part in (
                    product.product_name,
                    " ".join(product.search_keywords or []),
                )
                if part
            )
            for adapter in self.adapters:
                try:
                    offer = adapter.search(
                        query=search_query,
                        use_live=self.use_live_apis,
                        product_id=product.matched_demo_id,
                        brand=product.brand,
                        model=product.model,
                        category=product.category,
                    )
                    if offer is not None:
                        offers.append(offer)
                except LiveApiNotConfiguredError as exc:
                    adapter_errors.append(
                        {"store": adapter.store_name, "error": str(exc)}
                    )
                except Exception as exc:  # noqa: BLE001 - isolate individual adapter failures
                    adapter_errors.append(
                        {"store": adapter.store_name, "error": f"Adapter error: {exc}"}
                    )

        # Sort by in-stock status first, then lowest total price (product + delivery)
        offers.sort(key=lambda item: (not item.in_stock, item.total_price, item.price))

        best_offer: ProductOffer | None = None
        highest_total: float | None = None
        savings = 0.0

        in_stock_offers = [offer for offer in offers if offer.in_stock]
        if in_stock_offers:
            best_offer = in_stock_offers[0]
            best_offer.is_best_price = True
            highest_total = max(offer.total_price for offer in in_stock_offers)
            savings = max(0.0, highest_total - best_offer.total_price)

        if used_verified_db:
            is_demo = False
            notice = (
                "VERIFIED DATABASE PRICES: Showing real store prices saved in your "
                "Manage Prices database."
            )
        elif not offers:
            is_demo = False
            notice = (
                "No saved verified prices yet for this item. Use the Live Store Search Links "
                "below to check real current prices on Pakistani stores, then click "
                "'Save Real Price' to store and compare them!"
            )
        else:
            is_demo = any(offer.is_demo for offer in offers) or not self.use_live_apis
            notice = (
                "DEMO DATA NOTICE: Prices, delivery charges, and stock shown below are "
                "simulated sample figures — not live store prices. Add real prices on the Manage Prices page."
                if is_demo
                else "Live store API pricing retrieved from configured store adapters."
            )

        return ComparisonSummary(
            product=product,
            offers=offers,
            best_offer=best_offer,
            highest_total_price=highest_total,
            savings_vs_highest=savings,
            is_demo_data=is_demo,
            notice=notice,
            adapter_errors=adapter_errors,
            store_search_links=build_store_search_links(product),
        )
