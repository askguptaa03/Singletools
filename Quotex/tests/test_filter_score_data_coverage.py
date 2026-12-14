"""Regression tests for additive Filter Score data-coverage diagnostics."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "market_analyzer"))
from analyzer import calculate_filter_score


class FilterScoreDataCoverageTests(unittest.TestCase):
    def test_missing_inputs_are_reported_as_unavailable(self):
        result = calculate_filter_score({}, {})
        self.assertEqual(result["score_data_coverage"], 0.0)
        self.assertEqual(result["score_available_weight"], 0.0)
        self.assertEqual(result["score_total_weight"], 100.0)
        self.assertFalse(result["filter_breakdown"]["payout"]["available"])
        self.assertFalse(result["filter_breakdown"]["multi_timeframe"]["available"])
        self.assertIsNone(result["observed_score"])

    def test_fully_observed_inputs_report_full_coverage(self):
        indicators = {
            "direction": "BULLISH",
            "adx": 40,
            "atr_pct": 0.2,
            "level": "MEDIUM",
            "support_resistance_detail": {
                "safe_entry": True,
                "nearest_support": 1.0,
                "nearest_resistance": 2.0,
                "support_distance_atr": 2.0,
                "resistance_distance_atr": 2.0,
            },
            "candlestick_pattern_detail": {
                "name": "Bullish Engulfing",
                "reliability_score": 100,
            },
        }
        signal_data = {
            "multi_tf_status": {"status": "CONFIRMED"},
            "payout_pct": 95,
        }
        result = calculate_filter_score(indicators, signal_data)
        self.assertEqual(result["score_data_coverage"], 100.0)
        self.assertEqual(result["score_available_weight"], 100.0)
        self.assertEqual(result["filter_score"], 100.0)
        self.assertEqual(result["observed_score"], 100.0)
        self.assertTrue(all(x["available"] for x in result["filter_breakdown"].values()))

    def test_coverage_is_additive_and_does_not_reweight_existing_score(self):
        indicators = {"direction": "BULLISH", "adx": 40}
        result = calculate_filter_score(indicators, {})
        self.assertEqual(result["score_data_coverage"], 35.0)
        # Existing scoring semantics remain intact, including neutral 8-point
        # placeholders for unavailable SR and MTF inputs.
        self.assertEqual(result["filter_score"], 51.0)
        # Diagnostic normalization is additive and is not substituted for
        # the raw score or used to relax mandatory gates.
        self.assertEqual(result["observed_score"], 100.0)


if __name__ == "__main__":
    unittest.main()
