import pandas as pd

from master_engine import analyze, strategy_catalog


def test_exhaustion_reversal_is_featured_first():
    catalog = strategy_catalog()
    assert catalog[0]["id"] == "exhaustion_reversal"
    assert catalog[0]["featured"] is True


def test_selected_strategy_without_selection_fails_closed():
    idx = pd.date_range("2026-01-01", periods=30, freq="min")
    close = pd.Series([1.0 + i * 0.0001 for i in range(30)], index=idx)
    df = pd.DataFrame({"open": close.shift(1).fillna(close.iloc[0]),
                       "high": close + 0.0002, "low": close - 0.0002, "close": close,
                       "volume": 100}, index=idx)
    result = analyze(df, indicators={}, timeframe="1m", mode="selected-strategy", strategy=None)
    assert result["signal"] == "WAIT"
    assert "Choose a valid strategy" in result["wait_reason"]


def test_auto_adaptive_has_featured_strategy_in_candidate_catalog():
    catalog = strategy_catalog()
    ids = {item["id"] for item in catalog}
    assert "exhaustion_reversal" in ids
    assert len(ids) >= 5
