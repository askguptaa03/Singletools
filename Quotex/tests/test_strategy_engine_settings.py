from settings_store import SettingsStore


def test_strategy_engine_and_one_minute_defaults_persist(tmp_path):
    store = SettingsStore(str(tmp_path / "settings.json"))
    data = store.get()
    assert data["strategy_engine"]["mode"] == "adaptive"
    assert data["strategy_engine"]["strategy"] == "exhaustion_reversal"
    assert data["strategy_engine"]["chart_timeframe"] == "1m"
    assert data["scanner"]["enabled_timeframes"] == ["1m"]
    updated = store.update({"strategy_engine": {"mode": "selected-strategy", "strategy": "exhaustion_reversal"}})
    assert updated["strategy_engine"]["mode"] == "selected-strategy"
    assert updated["risk_controls"]["verified_loss_streak_limit"] == 3
