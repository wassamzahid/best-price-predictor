from .base import BaseStoreAdapter, LiveApiNotConfiguredError, ProductOffer


class DarazAdapter(BaseStoreAdapter):
    """Store adapter for Daraz.pk."""

    store_slug = "daraz"
    store_name = "Daraz.pk"
    store_url = "https://www.daraz.pk"
    badge_color = "#f85606"
    live_api_env_var = "DARAZ_API_KEY"

    def search_live(
        self,
        *,
        query: str,
        brand: str = "",
        model: str = "",
        category: str = "",
    ) -> ProductOffer | None:
        raise LiveApiNotConfiguredError(
            "Daraz.pk Open Platform live integration requires an authorized partner endpoint."
        )
