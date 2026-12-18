from __future__ import annotations

from .base import BaseStoreAdapter
from .daraz import DarazAdapter
from .homeshopping import HomeShoppingAdapter
from .priceoye import PriceOyeAdapter
from .shophive import ShophiveAdapter
from .telemart import TelemartAdapter


def get_registered_adapters() -> list[BaseStoreAdapter]:
    """Return instantiated store adapters in display order."""
    return [
        DarazAdapter(),
        PriceOyeAdapter(),
        TelemartAdapter(),
        HomeShoppingAdapter(),
        ShophiveAdapter(),
    ]
