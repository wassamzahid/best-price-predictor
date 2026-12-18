from .base import BaseStoreAdapter, LiveApiNotConfiguredError, ProductOffer


class TelemartAdapter(BaseStoreAdapter):
    """Store adapter for Telemart.pk."""

    store_slug = "telemart"
    store_name = "Telemart.pk"
    store_url = "https://www.telemart.pk"
    badge_color = "#1d4ed8"
    live_api_env_var = "TELEMART_API_KEY"

    def search_live(
        self,
        *,
        query: str,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        raise LiveApiNotConfiguredError(
            "Telemart.pk authorized live API endpoint is not yet configured."
        )
