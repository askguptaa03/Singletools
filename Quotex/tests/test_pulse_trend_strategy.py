import numpy as np
import pandas as pd
from master_engine import analyze, strategy_catalog


def _frame():
    close = np.linspace(1.1000, 1.1500, 60)
    close[-1] = close[-2] + 0.0015
    open_ = close.copy()
    open_[-1] = close[-1] - 0.0008
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) + 0.0005,
                         "low": np.minimum(open_, close) - 0.0005, "close": close,
                         "volume": np.ones(len(close))},
                        index=pd.date_range("2026-01-01", periods=len(close), freq="min"))


def test_pulse_trend_9_21_is_in_strategy_catalog():
    assert "pulse_trend_9_21" in {x["id"] for x in strategy_catalog()}


def test_pulse_trend_9_21_confirms_bullish_closed_candle():
    result = analyze(_frame(), indicators={"ema_9": 1.148, "ema_21": 1.143, "rsi": 61, "adx": 27},
                     timeframe="1m", mode="selected-strategy", strategy="pulse_trend_9_21", quality_mode="balanced")
    assert result["signal"] == "BUY"
    assert result["strategy"] == "pulse_trend_9_21"
    assert result["confidence_basis"].startswith("Evidence score only")


def test_pulse_trend_9_21_rejects_rsi_conflict():
    result = analyze(_frame(), indicators={"ema_9": 1.148, "ema_21": 1.143, "rsi": 45, "adx": 27},
                     timeframe="1m", mode="selected-strategy", strategy="pulse_trend_9_21", quality_mode="balanced")
    assert result["signal"] == "WAIT"
