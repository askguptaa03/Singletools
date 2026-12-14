from datetime import datetime, timezone
from types import SimpleNamespace

from signal_journal_store import SignalJournalStore, attach_broker_event_callbacks


def _result(signal="BUY", mandatory=True):
    return {
        "confluence": {"signal": signal, "confidence": 76},
        "mandatory_pass": mandatory,
        "filter_score": 82,
        "master_analysis": {"strategy": "pulse_trend_9_21", "strategy_label": "Pulse Trend 9/21"},
        "generated_at": "2026-12-13T12:00:00+00:00",
        "entry_window_end": "2026-12-13T12:01:00+00:00",
        "timeframe_seconds": 60,
    }


def test_journal_records_qualified_signal_and_never_claims_broker_win(tmp_path):
    store = SignalJournalStore(str(tmp_path / "journal.json"))
    row = store.record("EURUSD_otc", "1m", _result())
    assert row["journal_status"] == "SIGNAL_RECORDED"
    assert row["broker_result_verified"] is False
    assert row["broker_result"] == "UNVERIFIED_NO_BROKER_ORDER_ID"
    assert store.list()["total"] == 1


def test_journal_deduplicates_same_candle_and_rejects_nonqualified(tmp_path):
    store = SignalJournalStore(str(tmp_path / "journal.json"))
    first = store.record("EURUSD_otc", "1m", _result())
    second = store.record("EURUSD_otc", "1m", _result())
    assert first["signal_id"] == second["signal_id"]
    assert store.record("GBPUSD_otc", "1m", _result("SELL", False)) is None
    assert store.list()["total"] == 1


def test_unique_quotex_order_open_and_close_verifies_matching_signal(tmp_path):
    store = SignalJournalStore(str(tmp_path / "journal.json"))
    signal = store.record("EURUSD_otc", "1m", _result())
    opened = SimpleNamespace(
        order_id="req-1", broker_order_id="broker-1", asset="EURUSD_otc",
        amount=1.0, direction=SimpleNamespace(value="call"), duration=60,
        status=SimpleNamespace(value="open"), placed_at=datetime(2026, 12, 13, 12, 0, 30, tzinfo=timezone.utc),
        expires_at=None, open_price=1.1, close_price=None, profit=None, payout=None, uid=7,
    )
    open_row = store.record_broker_open(opened)
    assert open_row["signal_id"] == signal["signal_id"]
    assert open_row["signal_match_status"] == "MATCHED_EXACT_WINDOW_ASSET_DIRECTION_EXPIRY"

    closed = SimpleNamespace(
        order_id="req-1", broker_order_id="broker-1", asset="EURUSD_otc",
        amount=1.0, direction=SimpleNamespace(value="call"), duration=60,
        status=SimpleNamespace(value="win"), placed_at=opened.placed_at,
        expires_at=datetime(2026, 12, 13, 12, 1, 30, tzinfo=timezone.utc),
        open_price=1.1, close_price=1.2, profit=0.8, payout=80.0, uid=7,
    )
    close_row = store.record_broker_close(closed)
    assert close_row["result_verified"] is True
    assert close_row["result_status"] == "WIN"
    signal_row = store.list()["signals"][0]
    assert signal_row["broker_result"] == "WIN"
    assert signal_row["broker_result_verified"] is True
    assert signal_row["broker_profit"] == 0.8
    assert signal_row["signal_attribution_status"] == "AUTO_CORRELATED_NOT_USER_CONFIRMED"
    assert signal_row["signal_attribution_confirmed"] is False


def test_ambiguous_or_wrong_expiry_orders_are_not_linked(tmp_path):
    store = SignalJournalStore(str(tmp_path / "journal.json"))
    store.record("EURUSD_otc", "1m", _result())
    order = SimpleNamespace(
        order_id="req-2", broker_order_id="broker-2", asset="EURUSD_otc",
        amount=1.0, direction=SimpleNamespace(value="call"), duration=120,
        status=SimpleNamespace(value="open"), placed_at=datetime(2026, 12, 13, 12, 0, 30, tzinfo=timezone.utc),
        expires_at=None, open_price=1.1, close_price=None, profit=None, payout=None, uid=7,
    )
    row = store.record_broker_open(order)
    assert row["signal_id"] is None
    assert row["signal_match_status"] == "UNMATCHED_NO_SIGNAL_IN_ENTRY_WINDOW"
    assert store.list_broker_orders()["total"] == 1


def test_client_event_callbacks_attach_once_and_persist_order_events(tmp_path):
    class FakeClient:
        def __init__(self):
            self.callbacks = {}
        def add_event_callback(self, name, callback):
            self.callbacks.setdefault(name, []).append(callback)

    store = SignalJournalStore(str(tmp_path / "journal.json"))
    client = FakeClient()
    assert attach_broker_event_callbacks(client, store) is True
    assert attach_broker_event_callbacks(client, store) is True
    assert len(client.callbacks["order_opened"]) == 1
    assert len(client.callbacks["order_closed"]) == 1
    assert len(client.callbacks["orders_opened_updated"]) == 1


def test_multiple_candidate_signals_are_marked_ambiguous(tmp_path):
    store = SignalJournalStore(str(tmp_path / "journal.json"))
    first_result = _result()
    first_result["candle_start"] = "2026-12-13T11:59:00+00:00"
    second_result = _result()
    second_result["generated_at"] = "2026-12-13T12:00:10+00:00"
    second_result["entry_window_end"] = "2026-12-13T12:01:10+00:00"
    second_result["candle_start"] = "2026-12-13T11:59:10+00:00"
    store.record("EURUSD_otc", "1m", first_result)
    store.record("EURUSD_otc", "1m", second_result)
    order = SimpleNamespace(
        order_id="req-amb", broker_order_id="broker-amb", asset="EURUSD_otc",
        amount=1.0, direction=SimpleNamespace(value="call"), duration=60,
        status=SimpleNamespace(value="open"), placed_at=datetime(2026, 12, 13, 12, 0, 30, tzinfo=timezone.utc),
        expires_at=None, open_price=1.1, close_price=None, profit=None, payout=None, uid=7,
    )
    row = store.record_broker_open(order)
    assert row["signal_id"] is None
    assert row["signal_match_status"] == "UNMATCHED_AMBIGUOUS_MULTIPLE_SIGNALS"


def test_broker_settlements_automatically_rebuild_master_performance(tmp_path):
    import json

    store = SignalJournalStore(str(tmp_path / "journal.json"))
    signal = store.record("EURUSD_otc", "1m", _result())
    opened = SimpleNamespace(
        order_id="req-auto", broker_order_id="broker-auto", asset="EURUSD_otc",
        amount=1.0, direction=SimpleNamespace(value="call"), duration=60,
        status=SimpleNamespace(value="open"), placed_at=datetime(2026, 12, 13, 12, 0, 30, tzinfo=timezone.utc),
        expires_at=None, open_price=1.1, close_price=None, profit=None, payout=None, uid=7,
    )
    store.record_broker_open(opened)
    closed = SimpleNamespace(
        order_id="req-auto", broker_order_id="broker-auto", asset="EURUSD_otc",
        amount=1.0, direction=SimpleNamespace(value="call"), duration=60,
        status=SimpleNamespace(value="win"), placed_at=opened.placed_at,
        expires_at=datetime(2026, 12, 13, 12, 1, 30, tzinfo=timezone.utc),
        open_price=1.1, close_price=1.2, profit=0.8, payout=80.0, uid=7,
    )
    store.record_broker_close(closed)
    path = tmp_path / "master_strategy_performance.json"
    data = json.loads(path.read_text())
    strategy = data["broker_observed"]["strategies"]["pulse_trend_9_21"]
    pair = data["broker_observed"]["strategy_pairs"]["pulse_trend_9_21::EURUSD_otc"]
    assert strategy["samples"] == 1
    assert strategy["wins"] == 1
    assert strategy["observed_win_rate_pct"] == 100.0
    assert strategy["net_profit"] == 0.8
    assert pair["samples"] == 1
    assert data["results"] == {}
    assert strategy["attribution"] == "automatic_correlation_not_user_confirmed"

    # Duplicate close events must not inflate the count.
    store.record_broker_close(closed)
    data = json.loads(path.read_text())
    assert data["broker_observed"]["verified_correlations"] == 1


def test_automatic_collector_preserves_legacy_walk_forward_rows(tmp_path):
    import json

    performance_path = tmp_path / "master_strategy_performance.json"
    performance_path.write_text(json.dumps({
        "pulse_trend_9_21": {
            "strategy": "pulse_trend_9_21", "timeframe": "1m",
            "oos_samples": 120, "oos_accuracy": 57.5,
            "eligible_for_adaptive_bonus": True,
        }
    }))
    store = SignalJournalStore(str(tmp_path / "journal.json"))
    data = json.loads(performance_path.read_text())
    assert data["results"]["pulse_trend_9_21"]["oos_samples"] == 120
    assert data["results"]["pulse_trend_9_21"]["eligible_for_adaptive_bonus"] is True
