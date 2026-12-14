import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "market_analyzer"))
from webapp.master_strategy_backtest_engine import MasterStrategyBacktestEngine


def test_aggregate_sums_strategy_outcomes_and_never_publishes_adaptive_bonus():
    engine = object.__new__(MasterStrategyBacktestEngine)
    engine._horizon = 2
    engine._payout = 80.0
    engine._results = {
        "EURUSD_otc": {"results": {"exhaustion_reversal": {
            "strategy": "Exhaustion & Reversal", "oos_samples": 12,
            "oos_wins": 8, "oos_losses": 3, "oos_ties": 1,
            "oos_net_return_per_unit": 3.4}}},
        "GBPUSD_otc": {"results": {"exhaustion_reversal": {
            "strategy": "Exhaustion & Reversal", "oos_samples": 10,
            "oos_wins": 6, "oos_losses": 4, "oos_ties": 0,
            "oos_net_return_per_unit": 0.8}}},
    }
    result = engine._aggregate()
    row = result["strategies"]["exhaustion_reversal"]
    assert result["timeframe"] == "1m"
    assert result["horizon_candles"] == 2
    assert result["payout_pct_assumed"] == 80.0
    assert row["oos_samples"] == 22
    assert row["oos_wins"] == 14
    assert row["oos_losses"] == 7
    assert row["oos_ties"] == 1
    assert row["assets_tested"] == 2
    assert row["eligible_for_adaptive_bonus"] is False
    assert result["adaptive_bonus_published"] is False
