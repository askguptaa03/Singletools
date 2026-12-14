"""Background 1-minute Master Strategy walk-forward backtest.

Uses only closed OHLCV candles and the shared master_engine playbooks.
This is an offline candle simulation, never a broker settlement or a trade.
"""
from __future__ import annotations

import threading
import time
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List

_MARKET_DIR = Path(__file__).resolve().parents[1]
if str(_MARKET_DIR) not in sys.path:
    sys.path.insert(0, str(_MARKET_DIR))
from master_strategy_backtest import walk_forward_report


class MasterStrategyBacktestEngine:
    def __init__(self, fetch_candles: Callable[[str, str, int], Any]):
        self.fetch_candles = fetch_candles
        self._lock = threading.RLock()
        self._pause = threading.Event(); self._pause.set()
        self._stop = threading.Event()
        self._thread = None
        self._state = "STOPPED"
        self._started = None
        self._finished = None
        self._assets: List[str] = []
        self._current_asset = None
        self._processed = 0
        self._error = None
        self._horizon = 1
        self._payout = 80.0
        self._results: Dict[str, Any] = {}
        self._summary: Dict[str, Any] = {}

    def start(self, assets: List[str], candle_count: int, horizon: int = 1, payout_pct: float = 80.0):
        with self._lock:
            if self._state in ("RUNNING", "PAUSED"):
                return {"ok": False, "error": "Master Strategy Backtest is already running."}
            if not assets:
                return {"ok": False, "error": "Select at least one OTC asset."}
            if candle_count not in (500, 1000, 1500, 2000, 3000, 5000):
                return {"ok": False, "error": "Unsupported candle count."}
            if horizon not in (1, 2, 3, 5):
                return {"ok": False, "error": "Expiry horizon must be 1, 2, 3 or 5 candles."}
            if not 1 <= payout_pct <= 100:
                return {"ok": False, "error": "Payout assumption must be between 1 and 100."}
            self._assets = list(dict.fromkeys(assets))
            self._horizon = horizon; self._payout = payout_pct
            self._processed = 0; self._results = {}; self._summary = {}; self._error = None
            self._current_asset = None; self._started = time.time(); self._finished = None
            self._stop.clear(); self._pause.set(); self._state = "RUNNING"
            self._thread = threading.Thread(target=self._run, args=(candle_count, horizon, payout_pct), daemon=True)
            self._thread.start()
            return {"ok": True, "message": "Master Strategy Backtest started", "assets": len(self._assets)}

    def _run(self, candle_count: int, horizon: int, payout_pct: float):
        for asset in self._assets:
            if self._stop.is_set(): break
            self._pause.wait()
            if self._stop.is_set(): break
            with self._lock:
                self._current_asset = asset
            try:
                df = self.fetch_candles(asset, "1m", candle_count)
                if df is None or len(df) < 120:
                    raise ValueError(f"Insufficient closed candles ({0 if df is None else len(df)}; need at least 120).")
                report = walk_forward_report(df, timeframe="1m", horizon=horizon,
                                             payout_pct=payout_pct, min_samples=100)
                report["asset"] = asset
                report["candles_used"] = int(len(df))
                report["dataset_origin"] = "quotex_historical_candles_offline_simulation"
                report["broker_verified"] = False
                for evidence in (report.get("results") or {}).values():
                    evidence["eligible_for_adaptive_bonus"] = False
                    evidence["qualification_reason"] = "Offline candle simulation is not independently validated OOS evidence."
                with self._lock: self._results[asset] = report
            except Exception as exc:
                with self._lock:
                    self._results[asset] = {"asset": asset, "status": "ERROR", "error": str(exc)}
                    self._error = f"{asset}: {exc}"
            finally:
                with self._lock: self._processed += 1
        with self._lock:
            self._summary = self._aggregate()
            self._state = "STOPPED"
            self._finished = time.time()
            self._current_asset = None

    def _aggregate(self):
        agg = {}
        for asset, report in self._results.items():
            for sid, row in (report.get("results") or {}).items():
                a = agg.setdefault(sid, {"strategy": row.get("strategy", sid), "oos_samples": 0,
                                          "oos_wins": 0, "oos_losses": 0, "oos_ties": 0,
                                          "net_return_per_unit": 0.0, "assets_tested": 0})
                a["oos_samples"] += int(row.get("oos_samples", 0) or 0)
                a["oos_wins"] += int(row.get("oos_wins", 0) or 0)
                a["oos_losses"] += int(row.get("oos_losses", 0) or 0)
                a["oos_ties"] += int(row.get("oos_ties", 0) or 0)
                a["net_return_per_unit"] += float(row.get("oos_net_return_per_unit", 0) or 0)
                a["assets_tested"] += 1
        for a in agg.values():
            decisive = a["oos_wins"] + a["oos_losses"]
            a["oos_accuracy"] = round(a["oos_wins"] / decisive * 100, 2) if decisive else None
            a["eligible_for_adaptive_bonus"] = False  # requires independent trusted dataset publication
            a["timeframe"] = "1m"
        return {"timeframe": "1m", "horizon_candles": self._horizon,
                "payout_pct_assumed": self._payout,
                "dataset_origin": "live_quotex_historical_candles_offline_simulation",
                "broker_verified": False, "adaptive_bonus_published": False,
                "strategies": agg,
                "warning": "Walk-forward candle simulation only. Not broker-verified, and not eligible to publish adaptive bonus automatically."}

    def pause(self):
        with self._lock:
            if self._state != "RUNNING": return {"ok": False, "error": "Backtest is not running."}
            self._pause.clear(); self._state = "PAUSED"
            return {"ok": True}

    def resume(self):
        with self._lock:
            if self._state != "PAUSED": return {"ok": False, "error": "Backtest is not paused."}
            self._pause.set(); self._state = "RUNNING"
            return {"ok": True}

    def stop(self):
        with self._lock:
            if self._state not in ("RUNNING", "PAUSED"): return {"ok": False, "error": "Backtest is not running."}
            self._stop.set(); self._pause.set()
            return {"ok": True, "message": "Stop requested; current asset will finish."}

    def status(self):
        with self._lock:
            total = len(self._assets)
            return {"state": self._state, "running": self._state in ("RUNNING", "PAUSED"),
                    "paused": self._state == "PAUSED", "total_assets": total,
                    "processed_assets": self._processed,
                    "percent_complete": round(self._processed / total * 100, 1) if total else 0,
                    "current_asset": self._current_asset, "error": self._error,
                    "started_at": self._started, "finished_at": self._finished}

    def results(self):
        with self._lock:
            return {"results": dict(self._results), "summary": dict(self._summary)}
