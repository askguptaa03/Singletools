from paper_trading_store import PaperTradingStore


def test_paper_outcomes_are_separate_and_user_marked(tmp_path):
    store = PaperTradingStore(str(tmp_path / "paper.json"))
    signal = {"signal_id": "EURUSD_otc|1m|BUY|t1", "asset": "EURUSD_otc",
              "timeframe": "1m", "signal": "BUY", "strategy": "exhaustion_reversal",
              "strategy_label": "Exhaustion & Reversal"}
    row = store.mark(signal, "WIN")
    assert row["marked_by_user"] is True
    assert row["source"] == "manual_paper_result"
    report = store.list()
    assert report["by_strategy"][0]["wins"] == 1
    assert "not broker-verified" in report["note"]
