from .base import BaseStoreAdapter, LiveApiNotConfiguredError, ProductOffer


class HomeShoppingAdapter(BaseStoreAdapter):
    """Store adapter for HomeShopping.pk."""

    store_slug = "homeshopping"
    store_name = "HomeShopping.pk"
    store_url = "https://homeshopping.pk"
    badge_color = "#0284c7"
    live_api_env_var = "HOMESHOPPING_API_KEY"

    def search_live(
        self,
        *,
        query: str,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        raise LiveApiNotConfiguredError(
            "HomeShopping.pk authorized live API endpoint is not yet configured."
        )
