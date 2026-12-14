import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hamza_don_real_estate.pipelines.recommendation.contracts import RecommendationRequest
from hamza_don_real_estate.pipelines.recommendation.orchestrator import (
    RecommendationPipeline,
    RecommendationUnavailable,
)


class FakeProvider:
    synthetic_demo = False

    def __init__(self, items):
        self.items = items

    def fetch(self, _request):
        return list(self.items)


class FakePredictor:
    synthetic_mode = False

    def __init__(self, values):
        self.values = values

    def predict(self, listing):
        return self.values[listing["property_id"]]


class RecommendationPipelineTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            {"property_id": "SAFE", "city": "Lahore", "locality": "Gulberg", "property_type": "house", "asking_price_pkr": 100},
            {"property_id": "GROWTH", "city": "Lahore", "locality": "DHA", "property_type": "house", "asking_price_pkr": 100},
        ]
        models = {
            "valuation": FakePredictor({"SAFE": 110, "GROWTH": 140}),
            "risk": FakePredictor({"SAFE": "low", "GROWTH": "high"}),
            "profit": FakePredictor({"SAFE": 4, "GROWTH": 24}),
        }
        self.pipeline = RecommendationPipeline(
            listing_provider=FakeProvider(self.items),
            model_loader=lambda: models,
        )

    def test_ranking_goal_changes_recommendation_using_all_three_models(self):
        balanced = self.pipeline.run(RecommendationRequest(goal="balanced"))
        low_risk = self.pipeline.run(RecommendationRequest(goal="low_risk"))
        high_return = self.pipeline.run(RecommendationRequest(goal="high_return"))
        self.assertEqual(balanced.recommendations[0].property_id, "SAFE")
        self.assertEqual(low_risk.recommendations[0].property_id, "SAFE")
        self.assertEqual(high_return.recommendations[0].property_id, "GROWTH")
        self.assertEqual(high_return.evaluated_count, 2)
        self.assertEqual(high_return.skipped_count, 0)

    def test_empty_search_returns_no_recommendation_without_loading_models(self):
        pipeline = RecommendationPipeline(
            listing_provider=FakeProvider([]),
            model_loader=lambda: self.fail("Models should not load for an empty result"),
        )
        response = pipeline.run(RecommendationRequest(city="No Match"))
        self.assertEqual(response.recommendations, [])
        self.assertEqual(response.evaluated_count, 0)
        self.assertIn("No listings matched", response.answer)

    def test_invalid_budget_order_is_rejected_before_pipeline(self):
        with self.assertRaises(ValueError):
            RecommendationRequest(min_price_pkr=20, max_price_pkr=10)

    def test_all_unscorable_candidates_fail_closed(self):
        models = {
            "valuation": FakePredictor({"SAFE": 110, "GROWTH": 140}),
            "risk": FakePredictor({"SAFE": "unknown", "GROWTH": "unknown"}),
            "profit": FakePredictor({"SAFE": 4, "GROWTH": 24}),
        }
        pipeline = RecommendationPipeline(
            listing_provider=FakeProvider(self.items),
            model_loader=lambda: models,
        )
        with self.assertLogs("hamza_don_real_estate.pipelines.recommendation.orchestrator", level="ERROR"):
            with self.assertRaises(RecommendationUnavailable):
                pipeline.run(RecommendationRequest())


if __name__ == "__main__":
    unittest.main()
