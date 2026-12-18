from .base import BaseStoreAdapter, LiveApiNotConfiguredError, ProductOffer


class PriceOyeAdapter(BaseStoreAdapter):
    """Store adapter for PriceOye.pk."""

    store_slug = "priceoye"
    store_name = "PriceOye.pk"
    store_url = "https://priceoye.pk"
    badge_color = "#0d6efd"
    live_api_env_var = "PRICEOYE_API_KEY"

    def search_live(
        self,
        *,
        query: str,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        raise LiveApiNotConfiguredError(
            "PriceOye.pk authorized live API endpoint is not yet configured."
        )
