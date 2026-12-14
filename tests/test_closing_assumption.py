import os
import unittest

from hamza_don_real_estate.services.closing_assumption import ClosingAssumption
from hamza_don_real_estate.services.profit_rules import calculate_profit
from hamza_don_real_estate.services.risk_rules import risk_assessment


class ClosingAssumptionTests(unittest.TestCase):
    def test_worked_yield_example(self):
        closing = ClosingAssumption(30).closing_price(10_000_000)
        result = calculate_profit(closing, 50_000, 20_000, 10_000)
        self.assertEqual(closing, 7_000_000)
        self.assertEqual(result["gross_yield_pct"], 8.57)
        self.assertEqual(result["net_yield_pct"], 8.14)

    def test_invalid_discount_and_missing_rent(self):
        with self.assertRaises(ValueError): ClosingAssumption(100)
        self.assertIsNone(calculate_profit(7_000_000)["gross_yield_pct"])

    def test_risk_worsens_monotonically(self):
        good = risk_assessment({"legal_status": "verified", "document_completeness_pct": 100, "flood_zone": "clear", "crime_index_0_100": 0, "has_gas": True, "has_electricity": True, "has_water": True}, 1.0)
        bad = risk_assessment({"legal_status": "unclear", "document_completeness_pct": 50, "flood_zone": "high", "crime_index_0_100": 90, "has_gas": False, "has_electricity": False, "has_water": False}, 1.5)
        self.assertGreaterEqual(bad["score"], good["score"])


if __name__ == "__main__": unittest.main()
