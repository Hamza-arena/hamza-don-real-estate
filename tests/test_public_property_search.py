import unittest

from backend.app import create_app


class PublicPropertySearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False})
        cls.client = cls.app.test_client()

    def test_search_returns_verified_real_rows_and_filters(self):
        response = self.client.get("/api/public/properties/search?city=Lahore&property_type=house&max_price_pkr=50000000&min_bedrooms=3&limit=3")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["source"], "verified_real_listing_catalog")
        self.assertGreater(payload["total"], len(payload["items"]))
        self.assertLessEqual(len(payload["items"]), 3)
        for item in payload["items"]:
            self.assertEqual(item["city"], "lahore")
            self.assertEqual(item["property_type"], "house")
            self.assertLessEqual(item["asking_price_pkr"], 50_000_000)
            self.assertGreaterEqual(item["bedrooms"], 3)

    def test_invalid_numeric_filter_is_rejected(self):
        response = self.client.get("/api/public/properties/search?max_price_pkr=not-a-number")
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
