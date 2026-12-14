"""User-marked paper outcomes, kept separate from verified broker settlements.

These entries are educational/manual labels only. They are never merged into
broker verification or out-of-sample strategy performance.
"""
from __future__ import annotations
import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, List

_ALLOWED = {"WIN", "LOSS", "DRAW"}

class PaperTradingStore:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        if not self.path.exists():
            self._write([])

    def _read(self) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError, TypeError):
            return []

    def _write(self, rows: List[Dict[str, Any]]) -> None:
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(rows[-2000:], ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def mark(self, signal: Dict[str, Any], outcome: str, note: str = "") -> Dict[str, Any]:
        outcome = str(outcome or "").upper()
        if outcome not in _ALLOWED:
            raise ValueError("Outcome must be WIN, LOSS or DRAW")
        signal_id = str(signal.get("signal_id") or "").strip()
        if not signal_id:
            raise ValueError("A valid signal_id is required")
        row = {
            "signal_id": signal_id, "asset": signal.get("asset"),
            "timeframe": signal.get("timeframe"), "direction": signal.get("signal"),
            "strategy": signal.get("strategy"), "strategy_label": signal.get("strategy_label"),
            "outcome": outcome, "note": str(note or "")[:300],
            "marked_by_user": True, "source": "manual_paper_result", 
        }
        with self._lock:
            rows = self._read()
            rows = [x for x in rows if x.get("signal_id") != signal_id]
            rows.append(row)
            self._write(rows)
        return row

    def list(self, limit: int = 200) -> Dict[str, Any]:
        with self._lock:
            rows = self._read()
        rows.reverse()
        selected = rows[:max(1, min(int(limit), 500))]
        stats: Dict[str, Dict[str, Any]] = {}
        for row in rows:
            key = row.get("strategy") or "unknown"
            item = stats.setdefault(key, {"strategy": key, "strategy_label": row.get("strategy_label") or key,
                                          "wins": 0, "losses": 0, "draws": 0, "paper_samples": 0})
            outcome = row.get("outcome")
            if outcome == "WIN": item["wins"] += 1
            elif outcome == "LOSS": item["losses"] += 1
            elif outcome == "DRAW": item["draws"] += 1
            item["paper_samples"] += 1
        for item in stats.values():
            decided = item["wins"] + item["losses"]
            item["user_marked_win_rate_pct"] = round(item["wins"] / decided * 100, 2) if decided else None
        return {"trades": selected, "total": len(rows), "by_strategy": list(stats.values()),
                "note": "Paper results are manually marked by the user. They are not broker-verified outcomes or independently validated win rates."}
