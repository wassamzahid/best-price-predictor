from .base import BaseStoreAdapter, LiveApiNotConfiguredError, ProductOffer


class ShophiveAdapter(BaseStoreAdapter):
    """Store adapter for Shophive.com."""

    store_slug = "shophive"
    store_name = "Shophive.com"
    store_url = "https://www.shophive.com"
    badge_color = "#0369a1"
    live_api_env_var = "SHOPHIVE_API_KEY"

    def search_live(
        self,
        *,
        query: str,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        raise LiveApiNotConfiguredError(
            "Shophive.com authorized live API endpoint is not yet configured."
        )
