import unittest

from app.adapters import LiveApiNotConfiguredError, get_registered_adapters
from app.services.search_service import ProductSearchService
from app.services.vision_service import ProductVisionService


class AdapterAndSearchTests(unittest.TestCase):
    def test_registered_adapters_return_labelled_demo_offers(self):
        adapters = get_registered_adapters()
        self.assertGreaterEqual(len(adapters), 5)

        offer = adapters[0].search(
            query="Samsung Galaxy A55",
            use_live=False,
            product_id="samsung-galaxy-a55-5g",
        )
        self.assertIsNotNone(offer)
        self.assertTrue(offer.is_demo)
        self.assertEqual(offer.total_price, offer.price + offer.delivery_fee)

    def test_live_mode_raises_without_authorized_credentials(self):
        adapters = get_registered_adapters()
        with self.assertRaises(LiveApiNotConfiguredError):
            adapters[0].search(query="Samsung Galaxy A55", use_live=True)

    def test_search_service_highlights_lowest_total_price(self):
        vision = ProductVisionService(api_key="")
        recognized = vision.identify_product(demo_product_id="samsung-galaxy-a55-5g")
        summary = ProductSearchService(use_live_apis=False).compare_prices(recognized)

        self.assertTrue(summary.is_demo_data)
        self.assertIsNotNone(summary.best_offer)
        self.assertTrue(summary.best_offer.is_best_price)

        totals = [offer.total_price for offer in summary.offers]
        self.assertEqual(totals, sorted(totals))
        self.assertEqual(summary.best_offer.total_price, min(totals))
        self.assertGreater(summary.savings_vs_highest, 0)


if __name__ == "__main__":
    unittest.main()
