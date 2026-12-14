import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient

from hamza_don_real_estate.api.app import app
from hamza_don_real_estate.api.routes import recommendations as recommendation_route
from hamza_don_real_estate.pipelines.recommendation.orchestrator import RecommendationPipeline


class FakeProvider:
    synthetic_demo = True

    def fetch(self, _request):
        return [{
            "property_id": "API-QA-1", "city": "Lahore", "locality": "Gulberg",
            "property_type": "house", "asking_price_pkr": 100,
        }]


class FakePredictor:
    synthetic_mode = True

    def __init__(self, value):
        self.value = value

    def predict(self, _listing):
        return self.value


class RecommendationsApiTests(unittest.TestCase):
    def setUp(self):
        self.original_pipeline = recommendation_route.pipeline
        self.client = TestClient(app)
        self.models = {
            "risk": FakePredictor("low"),
            "valuation": FakePredictor(120),
            "profit": FakePredictor(12),
        }
        recommendation_route.pipeline = RecommendationPipeline(
            listing_provider=FakeProvider(), model_loader=lambda: self.models,
        )

    def tearDown(self):
        recommendation_route.pipeline = self.original_pipeline

    def test_endpoint_returns_ranked_recommendations_and_disclosure(self):
        response = self.client.post("/recommendations", json={"goal": "low_risk", "limit": 1})
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["recommendations"][0]["property_id"], "API-QA-1")
        self.assertEqual(payload["evaluated_count"], 1)
        self.assertEqual(payload["skipped_count"], 0)
        self.assertIn("SYNTHETIC DEVELOPMENT DEMO ONLY", payload["disclaimer"])

    def test_api_rejects_invalid_budget_range(self):
        response = self.client.post("/recommendations", json={
            "min_price_pkr": 200, "max_price_pkr": 100,
        })
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
