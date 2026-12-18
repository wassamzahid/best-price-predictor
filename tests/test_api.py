import io
import os
import tempfile
import unittest

from PIL import Image

from app import create_app
from app.services.local_db_service import LocalDatabaseService
from app.services.search_service import ProductSearchService
from app.services.vision_service import RecognizedProduct


class ApiRoutesTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_homepage_loads(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Best Price Predictor", res.data)

    def test_health_does_not_leak_secrets(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertIn("services", payload)
        self.assertNotIn("GEMINI_API_KEY", str(payload))
        self.assertNotIn("SUPABASE_KEY", str(payload))

    def test_compare_rejects_missing_input(self):
        res = self.client.post("/api/compare", data={})
        self.assertEqual(res.status_code, 400)
        self.assertIn("error", res.get_json())

    def test_compare_requires_product_name_with_image(self):
        buf = io.BytesIO()
        Image.new("RGB", (40, 40), color=(0, 120, 255)).save(buf, format="PNG")
        buf.seek(0)

        res = self.client.post(
            "/api/compare",
            data={"image": (buf, "phone.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("Product name is required", res.get_json()["error"])

    def test_compare_with_uploaded_image_and_hint(self):
        # Force demo recognition in unit test so it does not make a live Gemini network call
        self.app.config["GEMINI_API_KEY"] = ""
        buf = io.BytesIO()
        Image.new("RGB", (40, 40), color=(0, 120, 255)).save(buf, format="PNG")
        buf.seek(0)

        res = self.client.post(
            "/api/compare",
            data={
                "image": (buf, "airpods_pro.png"),
                "hint": "Apple AirPods Pro",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(payload["image"]["format"], "PNG")
        self.assertEqual(payload["comparison"]["product"]["brand"], "Apple")
        self.assertTrue(payload["comparison"]["is_demo_data"])
        self.assertIsNotNone(payload["comparison"]["best_offer"])

    def test_compare_with_demo_preset(self):
        res = self.client.post(
            "/api/compare",
            data={"demo_product_id": "xiaomi-smart-band-9"},
        )
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertEqual(payload["comparison"]["product"]["brand"], "Xiaomi")
        self.assertEqual(payload["comparison"]["best_offer"]["store_slug"], "priceoye")

    def test_history_returns_labelled_demo_fallback_and_filters_by_product(self):
        res = self.client.get("/api/history?product_id=samsung-galaxy-a55-5g&limit=10")
        self.assertEqual(res.status_code, 200)
        payload = res.get_json()
        self.assertTrue(payload["is_demo_data"])
        self.assertEqual(payload["source"], "demo_fallback")
        self.assertGreater(len(payload["records"]), 0)
        self.assertLessEqual(len(payload["records"]), 10)
        self.assertGreater(len(payload["series"]), 0)
        self.assertTrue(
            all(r["product_id"] == "samsung-galaxy-a55-5g" for r in payload["records"])
        )

    def test_homepage_contains_table_filters_and_price_history(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"freeDeliveryFilter", res.data)
        self.assertIn(b"offerSortSelect", res.data)
        self.assertIn(b"offersTableWrapper", res.data)
        self.assertIn(b"priceHistoryChart", res.data)

    def test_manage_prices_crud_and_search_priority(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "test_prices.db")
            self.app.config["LOCAL_DB_PATH"] = db_path

            # Manage page loads
            page_res = self.client.get("/manage")
            self.assertEqual(page_res.status_code, 200)
            self.assertIn(b"Manage Verified Store Prices", page_res.data)

            # Create verified offer
            create_res = self.client.post(
                "/api/offers",
                json={
                    "product_name": "Redmi Note 13 Pro",
                    "brand": "Xiaomi",
                    "model": "23117RA68G",
                    "category": "Smartphones",
                    "store_slug": "priceoye",
                    "price": 69999,
                    "delivery_fee": 0,
                    "product_url": "https://priceoye.pk/mobiles/xiaomi",
                },
            )
            self.assertEqual(create_res.status_code, 201)
            offer_id = create_res.get_json()["offer"]["offer_id"]

            # List offers
            list_res = self.client.get("/api/offers")
            self.assertEqual(list_res.status_code, 200)
            self.assertEqual(list_res.get_json()["count"], 1)

            # Search service prioritizes verified DB offer over demo catalog
            recognized = RecognizedProduct(
                product_name="Redmi Note 13 Pro",
                brand="Xiaomi",
                model="23117RA68G",
                category="Smartphones",
                specifications={},
                recognition_mode="gemini",
                confidence_note="Test Gemini recognition",
                matched_demo_id=None,
            )
            db = LocalDatabaseService(db_path)
            summary = ProductSearchService(use_live_apis=False, local_db=db).compare_prices(recognized)
            self.assertFalse(summary.is_demo_data)
            self.assertEqual(summary.best_offer.store_slug, "priceoye")
            self.assertEqual(summary.best_offer.total_price, 69999.0)

            # Delete offer
            del_res = self.client.delete(f"/api/offers/{offer_id}")
            self.assertEqual(del_res.status_code, 200)
            self.assertEqual(self.client.get("/api/offers").get_json()["count"], 0)

    def test_itel_and_unbranded_toys_and_search_links(self):
        # itel preset
        res_itel = self.client.post("/api/compare", data={"demo_product_id": "itel-a70-smartphone"})
        self.assertEqual(res_itel.status_code, 200)
        itel_comp = res_itel.get_json()["comparison"]
        self.assertEqual(itel_comp["product"]["brand"].lower(), "itel")
        self.assertEqual(len(itel_comp["store_search_links"]), 5)

        # Unbranded toy preset
        res_toy = self.client.post("/api/compare", data={"demo_product_id": "generic-rc-stunt-car-toy"})
        self.assertEqual(res_toy.status_code, 200)
        toy_comp = res_toy.get_json()["comparison"]
        self.assertFalse(toy_comp["product"]["is_branded"])
        self.assertEqual(toy_comp["product"]["category"], "Toys & Games")
        self.assertTrue(any("daraz.pk" in link["search_url"] for link in toy_comp["store_search_links"]))

    def test_variant_aware_phone_matching_prefers_exact_tier_and_storage(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = LocalDatabaseService(os.path.join(tmp_dir, "variants.db"))
            db.save_offer(
                product_name="Xiaomi Redmi Note 13 8GB 128GB",
                brand="Xiaomi",
                model="Note 13",
                category="Smartphones",
                store_slug="daraz",
                product_title="Redmi Note 13 8GB/128GB",
                price=49999,
                delivery_fee=200,
                product_url="https://www.daraz.pk/catalog/?q=Redmi+Note+13",
            )
            db.save_offer(
                product_name="Xiaomi Redmi Note 13 Pro 8GB 256GB",
                brand="Xiaomi",
                model="Note 13 Pro",
                category="Smartphones",
                store_slug="priceoye",
                product_title="Redmi Note 13 Pro 8GB/256GB",
                price=72999,
                delivery_fee=0,
                product_url="https://priceoye.pk/search?q=Redmi+Note+13+Pro",
            )

            matched = db.find_matching_offers(
                query="Xiaomi Redmi Note 13 Pro",
                brand="Xiaomi",
                model="Note 13 Pro",
                variant="8GB/256GB",
                category="Smartphones",
            )
            self.assertEqual(len(matched), 1)
            self.assertEqual(matched[0].store_slug, "priceoye")
            self.assertEqual(matched[0].total_price, 72999.0)


if __name__ == "__main__":
    unittest.main()
