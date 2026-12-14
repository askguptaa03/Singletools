"""Persistent SignalPro recommendations and separately observed Quotex orders.

Broker settlement status is taken only from Quotex close events. Automatic
signal attribution uses strict time/asset/direction/duration correlation and
is explicitly not treated as proof of user intent.
"""
from __future__ import annotations
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

MAX_ENTRIES = 2000

def _as_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None

def _asset_key(value: Any) -> str:
    return "".join(ch for ch in str(value or "").upper() if ch.isalnum())

class SignalJournalStore:
    def __init__(self, path: str, broker_orders_path: str | None = None,
                 master_performance_path: str | None = None):
        self.path = Path(path)
        self.broker_orders_path = Path(broker_orders_path) if broker_orders_path else self.path.with_name("broker_order_journal.json")
        if master_performance_path:
            self._master_performance_path = Path(master_performance_path)
        elif self.path.parent.name == "webapp":
            self._master_performance_path = self.path.parent.parent / "master_strategy_performance.json"
        else:
            self._master_performance_path = self.path.parent / "master_strategy_performance.json"
        self._lock = threading.RLock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write([])
        if not self.broker_orders_path.exists():
            self._write_broker_orders([])
        # Rebuild the derived performance file from the durable journals at
        # startup. This makes the collector self-healing after a restart.
        self._refresh_master_performance()


    @property
    def master_performance_path(self) -> Path:
        # signal_journal.json lives in webapp/; the engine evidence file lives
        # one directory above it in market_analyzer/.
        return self._master_performance_path

    def _refresh_master_performance(self) -> Dict[str, Any]:
        """Atomically rebuild observed broker correlations without fabricating OOS.

        Only uniquely signal-linked Quotex order_opened + order_closed pairs
        with a recognized settlement status are included. These are still
        correlations, not proof that the user followed the recommendation.
        The separate `results` object is preserved for genuine walk-forward
        reports consumed by the adaptive bonus code.
        """
        with self._lock:
            existing: Dict[str, Any] = {}
            try:
                loaded = json.loads(self.master_performance_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    existing = loaded
            except (OSError, ValueError, TypeError):
                pass

            signals = {row.get("signal_id"): row for row in self._read()
                       if row.get("signal_id")}
            orders = self._read_broker_orders()
            strategies: Dict[str, Dict[str, Any]] = {}
            pairs: Dict[str, Dict[str, Any]] = {}
            included_order_ids = set()
            for order in orders:
                order_id = str(order.get("broker_order_id") or "")
                signal_id = order.get("signal_id")
                signal = signals.get(signal_id)
                status = str(order.get("result_status") or "").upper()
                if (not order_id or order_id in included_order_ids or not signal
                        or not order.get("result_verified")
                        or status not in ("WIN", "LOSS", "DRAW")
                        or order.get("signal_match_status") != "MATCHED_EXACT_WINDOW_ASSET_DIRECTION_EXPIRY"):
                    continue
                strategy = str(signal.get("strategy") or "").strip()
                if not strategy:
                    continue
                included_order_ids.add(order_id)
                asset = str(signal.get("asset") or order.get("asset") or "UNKNOWN")
                for bucket, key in ((strategies, strategy), (pairs, f"{strategy}::{asset}")):
                    row = bucket.setdefault(key, {
                        "strategy": strategy, "strategy_label": signal.get("strategy_label") or strategy,
                        "asset": asset if bucket is pairs else None,
                        "timeframe": signal.get("timeframe") or "1m",
                        "samples": 0, "wins": 0, "losses": 0, "draws": 0,
                        "net_profit": 0.0, "profit_observations": 0,
                    })
                    row["samples"] += 1
                    outcome_key = {"WIN": "wins", "LOSS": "losses", "DRAW": "draws"}[status]
                    row[outcome_key] += 1
                    profit = order.get("profit")
                    try:
                        if profit is not None:
                            row["net_profit"] += float(profit)
                            row["profit_observations"] += 1
                    except (TypeError, ValueError):
                        pass

            def finish(bucket: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
                out = {}
                for key, row in bucket.items():
                    decided = row["wins"] + row["losses"]
                    row["observed_win_rate_pct"] = round(row["wins"] / decided * 100, 2) if decided else None
                    row["net_profit"] = round(row["net_profit"], 4)
                    row["attribution"] = "automatic_correlation_not_user_confirmed"
                    row["source"] = "quotex_order_opened_and_order_closed_events"
                    out[key] = row
                return out

            # Older backtest publisher versions wrote strategy rows directly
            # at the document root. Preserve that valid evidence when upgrading
            # the file to the structured collector schema.
            if isinstance(existing.get("results"), dict):
                oos_results = existing["results"]
            elif "broker_observed" not in existing and "schema_version" not in existing:
                oos_results = {k: v for k, v in existing.items() if isinstance(v, dict)}
            else:
                oos_results = {}

            payload = {
                "schema_version": 1,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "timeframe": "1m",
                "broker_observed": {
                    "strategies": finish(strategies),
                    "strategy_pairs": finish(pairs),
                    "verified_correlations": len(included_order_ids),
                    "note": "Real Quotex settlements linked by exact time/asset/direction/expiry correlation. Not user-confirmed strategy attribution and not out-of-sample backtest evidence.",
                },
                # Preserve only genuine offline OOS evidence. Live outcomes
                # must never be relabeled as OOS or activate the bonus.
                "results": oos_results,
                "oos_evidence_note": "Only a validated chronological walk-forward report from a confirmed OTC 1m dataset belongs in results. Broker observations are tracked separately and do not grant adaptive bonus.",
            }
            path = self.master_performance_path
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
            return payload

    def _read(self) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError, TypeError):
            return []

    def _write(self, rows: List[Dict[str, Any]]) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(rows[-MAX_ENTRIES:], ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def record(self, asset: str, timeframe: str, result: Dict[str, Any]) -> Dict[str, Any] | None:
        signal = ((result.get("confluence") or {}).get("signal") or "").upper()
        if signal not in ("BUY", "SELL") or not result.get("mandatory_pass"):
            return None
        candle_start = result.get("candle_start")
        key = f"{asset}|{timeframe}|{signal}|{candle_start or result.get('generated_at', '')}"
        master = result.get("master_analysis") or {}
        now = time.time()
        row = {
            "signal_id": key,
            "asset": asset,
            "timeframe": timeframe,
            "signal": signal,
            "confidence": (result.get("confluence") or {}).get("confidence"),
            "filter_score": result.get("filter_score"),
            "strategy": master.get("strategy"),
            "strategy_label": master.get("strategy_label"),
            "regime": (result.get("regime") or {}).get("name"),
            "payout_pct": result.get("payout_pct"),
            "candle_start": candle_start,
            "generated_at": result.get("generated_at"),
            "entry_window_end": result.get("entry_window_end"),
            "candidate_expiry_timeframe": timeframe,
            "candidate_expiry_seconds": result.get("timeframe_seconds"),
            "expiry_validation": "UNVALIDATED_CANDIDATE",
            "recorded_at": now,
            "journal_status": "SIGNAL_RECORDED",
            "broker_result": "UNVERIFIED_NO_BROKER_ORDER_ID",
            "broker_result_verified": False,
        }
        with self._lock:
            rows = self._read()
            for old in rows:
                if old.get("signal_id") == key:
                    return old
            rows.append(row)
            self._write(rows)
        return row


    def _read_broker_orders(self) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self.broker_orders_path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError, TypeError):
            return []

    def _write_broker_orders(self, rows: List[Dict[str, Any]]) -> None:
        self.broker_orders_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.broker_orders_path.with_suffix(self.broker_orders_path.suffix + ".tmp")
        tmp.write_text(json.dumps(rows[-MAX_ENTRIES:], ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.broker_orders_path)

    @staticmethod
    def _order_dict(order: Any) -> Dict[str, Any]:
        def get(name: str):
            value = getattr(order, name, None)
            if hasattr(value, "value"):
                value = value.value
            if isinstance(value, datetime):
                return value.isoformat()
            return value
        return {name: get(name) for name in (
            "order_id", "broker_order_id", "asset", "amount", "direction",
            "duration", "status", "placed_at", "expires_at", "open_price",
            "close_price", "profit", "payout", "uid"
        )}

    def _match_signal(self, broker: Dict[str, Any]) -> tuple[str | None, str]:
        opened = _as_datetime(broker.get("placed_at"))
        if opened is None:
            return None, "UNMATCHED_NO_OPEN_TIME"
        wanted_direction = "BUY" if str(broker.get("direction", "")).lower() == "call" else "SELL" if str(broker.get("direction", "")).lower() == "put" else None
        if not wanted_direction:
            return None, "UNMATCHED_NO_DIRECTION"
        candidates = []
        for row in self._read():
            if _asset_key(row.get("asset")) != _asset_key(broker.get("asset")):
                continue
            if str(row.get("signal", "")).upper() != wanted_direction:
                continue
            if row.get("broker_order_id"):
                continue
            start = _as_datetime(row.get("generated_at"))
            end = _as_datetime(row.get("entry_window_end"))
            if start is None or end is None or not (start <= opened <= end):
                continue
            try:
                expected = int(row.get("candidate_expiry_seconds") or 0)
                actual = int(broker.get("duration") or 0)
                if expected and actual and expected != actual:
                    continue
            except (TypeError, ValueError):
                continue
            candidates.append(row)
        if len(candidates) == 1:
            return candidates[0].get("signal_id"), "MATCHED_EXACT_WINDOW_ASSET_DIRECTION_EXPIRY"
        if len(candidates) > 1:
            return None, "UNMATCHED_AMBIGUOUS_MULTIPLE_SIGNALS"
        return None, "UNMATCHED_NO_SIGNAL_IN_ENTRY_WINDOW"

    def record_broker_open(self, order: Any) -> Dict[str, Any]:
        broker = self._order_dict(order)
        broker_id = str(broker.get("broker_order_id") or broker.get("order_id") or "")
        if not broker_id:
            return {"stored": False, "reason": "missing_order_id"}
        with self._lock:
            rows = self._read_broker_orders()
            existing = next((r for r in rows if str(r.get("broker_order_id")) == broker_id), None)
            if existing:
                existing.update({k: v for k, v in broker.items() if v is not None})
                result = existing
            else:
                signal_id, match_status = self._match_signal(broker)
                result = {**broker, "broker_order_id": broker_id,
                          "signal_id": signal_id, "signal_match_status": match_status,
                          "result_status": "PENDING", "result_verified": False,
                          "result_source": "quotex_order_opened_event",
                          "recorded_at": time.time()}
                rows.append(result)
            self._write_broker_orders(rows)
            if result.get("signal_id"):
                signals = self._read()
                for signal in signals:
                    if signal.get("signal_id") == result["signal_id"]:
                        signal["broker_order_id"] = broker_id
                        signal["broker_result"] = "PENDING_SETTLEMENT"
                        signal["broker_result_verified"] = False
                        signal["broker_match_status"] = result.get("signal_match_status")
                        signal["signal_attribution_status"] = "AUTO_CORRELATED_NOT_USER_CONFIRMED"
                        signal["signal_attribution_confirmed"] = False
                self._write(signals)
            return dict(result)

    def record_broker_close(self, order: Any) -> Dict[str, Any]:
        broker = self._order_dict(order)
        broker_id = str(broker.get("broker_order_id") or broker.get("order_id") or "")
        if not broker_id:
            return {"stored": False, "reason": "missing_order_id"}
        status = str(broker.get("status") or "").lower()
        verified_status = status if status in ("win", "loss", "draw") else "unknown"
        with self._lock:
            rows = self._read_broker_orders()
            row = next((r for r in rows if str(r.get("broker_order_id")) == broker_id), None)
            if row is None:
                row = {"broker_order_id": broker_id, "signal_id": None,
                       "signal_match_status": "UNMATCHED_CLOSE_WITHOUT_OPEN",
                       "result_source": "quotex_order_closed_event", "recorded_at": time.time()}
                rows.append(row)
            row.update({k: v for k, v in broker.items() if v is not None})
            row["result_status"] = verified_status.upper()
            row["result_verified"] = verified_status in ("win", "loss", "draw")
            row["result_source"] = "quotex_order_closed_event"
            row["settled_at"] = broker.get("expires_at") or time.time()
            self._write_broker_orders(rows)
            if row.get("signal_id"):
                signals = self._read()
                for signal in signals:
                    if signal.get("signal_id") == row["signal_id"]:
                        signal["broker_result"] = verified_status.upper()
                        signal["broker_result_verified"] = row["result_verified"]
                        signal["broker_profit"] = broker.get("profit")
                        signal["broker_close_price"] = broker.get("close_price")
                        signal["broker_result_source"] = "quotex_order_closed_event"
                        signal["signal_attribution_status"] = "AUTO_CORRELATED_NOT_USER_CONFIRMED"
                        signal["signal_attribution_confirmed"] = False
                        signal["journal_status"] = "SETTLED" if row["result_verified"] else "SETTLEMENT_STATUS_UNKNOWN"
                self._write(signals)
            # Idempotent full rebuild means duplicate close notifications do
            # not inflate totals and old history survives process restarts.
            self._refresh_master_performance()
            return dict(row)

    def list_broker_orders(self, limit: int = 200) -> Dict[str, Any]:
        with self._lock:
            rows = self._read_broker_orders()
        rows.reverse()
        selected = rows[:max(1, min(int(limit), 500))]
        verified = sum(1 for r in rows if r.get("result_verified"))
        return {"orders": selected, "total": len(rows), "verified_results": verified,
                "note": "Broker WIN/LOSS is verified only for Quotex order_closed events. A linked signal is an exact-window/asset/direction/duration correlation, not proof the user intended that order to follow the signal."}

    def list(self, limit: int = 200) -> Dict[str, Any]:
        with self._lock:
            rows = self._read()
        rows.reverse()
        return {
            "signals": rows[:max(1, min(int(limit), 500))],
            "total": len(rows),
            "broker_result_verification": "Only a uniquely matched Quotex order_opened + order_closed event pair can verify a signal result.",
            "outcome_note": "Unmatched recommendations are not counted as WIN/LOSS. A linked broker settlement is verified as an account order result, while signal attribution remains an automatic correlation until user-confirmed.",
        }


def attach_broker_event_callbacks(client: Any, store: SignalJournalStore) -> bool:
    """Attach read-only callbacks once to the connected Quotex client."""
    if client is None or not hasattr(client, "add_event_callback"):
        return False
    if getattr(client, "_signalpro_broker_tracking_attached", False):
        return True

    def _on_opened(order: Any) -> None:
        try:
            store.record_broker_open(order)
        except Exception:
            # Tracking is best-effort and must never disrupt Quotex's event loop.
            return

    def _on_closed(order: Any) -> None:
        try:
            store.record_broker_close(order)
        except Exception:
            return

    def _on_opened_list(orders: Any) -> None:
        if isinstance(orders, list):
            for order in orders:
                _on_opened(order)

    client.add_event_callback("order_opened", _on_opened)
    client.add_event_callback("order_closed", _on_closed)
    client.add_event_callback("orders_opened_updated", _on_opened_list)
    client._signalpro_broker_tracking_attached = True
    return True
