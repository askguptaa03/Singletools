import pandas as pd
import master_strategy_backtest as backtest


def test_binary_outcome_uses_payout_and_reports_ties_separately():
    assert backtest._binary_trade_outcome("BUY", 100, 101, 80) == {
        "outcome": "WIN", "net_return_per_unit": 0.8
    }
    assert backtest._binary_trade_outcome("SELL", 100, 101, 80)["outcome"] == "LOSS"
    assert backtest._binary_trade_outcome("BUY", 100, 100, 80)["outcome"] == "TIE"


def test_walk_forward_enters_on_next_candle_open_and_respects_oos_window(monkeypatch):
    monkeypatch.setattr(backtest, "STRATEGIES", ["test_strategy"])
    monkeypatch.setattr(backtest, "analyze", lambda *a, **k: {"signal": "BUY"})
    n = 100
    df = pd.DataFrame({
        "open": [100.0] * n,
        "high": [102.0] * n,
        "low": [99.0] * n,
        "close": [101.0] * n,
    }, index=pd.date_range("2026-01-01", periods=n, freq="min", tz="UTC"))
    report = backtest.walk_forward_report(
        df, "1m", horizon=1, warmup=10, oos_start=0.6,
        min_samples=30, payout_pct=80,
    )
    row = report["results"]["test_strategy"]
    assert row["oos_samples"] == 40
    assert row["oos_wins"] == 40
    assert row["oos_losses"] == 0
    assert row["oos_accuracy"] == 100.0
    assert row["oos_roi_pct_per_unit"] == 80.0
    assert row["entry_price_basis"] == "next_candle_open"
    assert row["eligible_for_adaptive_bonus"] is True


def test_walk_forward_expiry_comparison_returns_each_horizon(monkeypatch):
    monkeypatch.setattr(backtest, "STRATEGIES", ["test_strategy"])
    monkeypatch.setattr(backtest, "analyze", lambda *a, **k: {"signal": "WAIT"})
    n = 30
    df = pd.DataFrame({
        "open": [100.0] * n, "high": [101.0] * n,
        "low": [99.0] * n, "close": [100.0] * n,
    }, index=pd.date_range("2026-01-01", periods=n, freq="min", tz="UTC"))
    report = backtest.walk_forward_expiry_report(
        df, horizons=(1, 2, 5), warmup=10, oos_start=0.5
    )
    assert set(report["expiry_comparison"]) == {"1", "2", "5"}
    assert "not a Quotex broker-verified result" in report["warning"]
