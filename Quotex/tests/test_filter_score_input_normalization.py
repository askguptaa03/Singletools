"""Regression tests for normalized live-provider scalar values."""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "market_analyzer"))
from analyzer import calculate_filter_score

try:
    import numpy as np
except Exception:  # pragma: no cover - NumPy is a project dependency
    np = None


class FilterScoreInputNormalizationTests(unittest.TestCase):
    def _inputs(self, safe_entry=True):
        return ({
            "direction": "bullish", "adx": "40", "atr_pct": "0.2", "level": "medium",
            "support_resistance_detail": {
                "safe_entry": safe_entry, "nearest_support": 1.0, "nearest_resistance": 2.0,
                "support_distance_atr": "2.0", "resistance_distance_atr": "2.0",
            },
            "candlestick_pattern_detail": {"name": "Bullish Engulfing", "reliability_score": 100},
        }, {"multi_tf_status": {"status": "confirmed"}, "payout_pct": "95"})

    def test_normalizes_string_numbers_and_case_insensitive_labels(self):
        indicators, signal = self._inputs()
        result = calculate_filter_score(indicators, signal)
        self.assertEqual(result["filter_score"], 100.0)
        self.assertTrue(result["mandatory_pass"])

    @unittest.skipIf(np is None, "NumPy not installed")
    def test_numpy_boolean_is_not_misread_as_failed_sr_gate(self):
        indicators, signal = self._inputs(np.bool_(True))
        result = calculate_filter_score(indicators, signal)
        self.assertTrue(result["filter_breakdown"]["support_resistance"]["passed"])
        self.assertTrue(result["mandatory_pass"])

    def test_non_numeric_inputs_remain_unavailable_not_exceptions(self):
        indicators, signal = self._inputs()
        indicators["adx"] = "not-a-number"
        signal["payout_pct"] = "unknown"
        result = calculate_filter_score(indicators, signal)
        self.assertFalse(result["filter_breakdown"]["adx"]["available"])
        self.assertFalse(result["filter_breakdown"]["payout"]["available"])


if __name__ == "__main__":
    unittest.main()
