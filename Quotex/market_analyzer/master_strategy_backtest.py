"""Offline OOS / walk-forward evaluator for Master Market-Reading playbooks.

Input: OHLCV CSV with a datetime index column (or a `timestamp` column).
Output: JSON-ready per-strategy OOS statistics. This never changes live signals.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict
import pandas as pd
from master_engine import STRATEGIES, analyze


def _load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    ts = "timestamp" if "timestamp" in df.columns else df.columns[0]
    df[ts] = pd.to_datetime(df[ts], utc=True, errors="coerce")
    df = df.dropna(subset=[ts]).set_index(ts).sort_index()
    for c in ("open", "high", "low", "close", "volume"):
        if c not in df.columns:
            if c == "volume":
                df[c] = 0.0
            else:
                raise ValueError(f"Missing required OHLC column: {c}")
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["open", "high", "low", "close"])


def _binary_trade_outcome(direction: str, entry: float, exit_price: float,
                          payout_pct: float = 80.0) -> Dict[str, Any]:
    """Score a binary-style direction call without treating ties as wins."""
    if direction not in ("BUY", "SELL") or not all(pd.notna(x) for x in (entry, exit_price)):
        return {"outcome": "INVALID", "net_return_per_unit": 0.0}
    if float(exit_price) == float(entry):
        return {"outcome": "TIE", "net_return_per_unit": 0.0}
    won = (direction == "BUY" and float(exit_price) > float(entry)) or           (direction == "SELL" and float(exit_price) < float(entry))
    return {
        "outcome": "WIN" if won else "LOSS",
        "net_return_per_unit": round(float(payout_pct) / 100.0, 6) if won else -1.0,
    }


def walk_forward_report(df: pd.DataFrame, timeframe: str, horizon: int = 1,
                        warmup: int = 80, oos_start: float = 0.60,
                        min_samples: int = 100, payout_pct: float = 80.0) -> Dict[str, Any]:
    """Evaluate signals strictly out-of-sample using next-bar open as entry.

    For a signal computed from candles ending at i-1, entry is candle i open
    and settlement proxy is candle i+horizon-1 close. This avoids entering at
    the already-closed signal candle's close. Ties are reported separately;
    their broker treatment must be confirmed from Quotex settlement events.
    """
    if df is None or df.empty:
        raise ValueError("No candle data supplied")
    required = {"open", "high", "low", "close"}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required OHLC columns: {sorted(missing)}")
    if horizon < 1:
        raise ValueError("horizon must be at least 1 candle")
    if not 0 < payout_pct <= 100:
        raise ValueError("payout_pct must be between 0 and 100")

    n = len(df)
    start = max(warmup, int(n * oos_start))
    out = {}
    for strategy in STRATEGIES:
        wins = losses = ties = signals = 0
        net_units = 0.0
        for i in range(start, n - horizon + 1):
            # Only information available before the entry candle is passed in.
            hist = df.iloc[:i].tail(warmup)
            r = analyze(hist, indicators={}, timeframe=timeframe,
                         mode="selected-strategy", strategy=strategy,
                         quality_mode="balanced")
            sig = r.get("signal")
            if sig not in ("BUY", "SELL"):
                continue
            entry = float(df["open"].iloc[i])
            exit_price = float(df["close"].iloc[i + horizon - 1])
            outcome = _binary_trade_outcome(sig, entry, exit_price, payout_pct)
            if outcome["outcome"] == "INVALID":
                continue
            signals += 1
            net_units += outcome["net_return_per_unit"]
            if outcome["outcome"] == "WIN":
                wins += 1
            elif outcome["outcome"] == "LOSS":
                losses += 1
            else:
                ties += 1

        decisive = wins + losses
        accuracy = (wins / decisive * 100.0) if decisive else None
        roi = (net_units / signals * 100.0) if signals else None
        out[strategy] = {
            "strategy": strategy,
            "oos_samples": signals,
            "oos_wins": wins,
            "oos_losses": losses,
            "oos_ties": ties,
            "oos_accuracy": round(accuracy, 2) if accuracy is not None else None,
            "oos_net_return_per_unit": round(net_units, 4),
            "oos_roi_pct_per_unit": round(roi, 2) if roi is not None else None,
            "payout_pct_assumed": float(payout_pct),
            "eligible_for_adaptive_bonus": bool(signals >= min_samples and decisive >= min_samples),
            "timeframe": timeframe,
            "horizon_candles": horizon,
            "entry_price_basis": "next_candle_open",
            "settlement_price_basis": "expiry_candle_close",
            "tie_policy": "reported_separately; broker settlement may differ",
        }
    return {"schema_version": 2, "timeframe": timeframe,
            "horizon_candles": horizon, "payout_pct_assumed": float(payout_pct),
            "dataset_origin": "user_supplied_ohlc_csv_unverified",
            "broker_verified": False,
            "oos_start": oos_start, "entry_price_basis": "next_candle_open",
            "settlement_price_basis": "expiry_candle_close", "results": out}


def walk_forward_expiry_report(df: pd.DataFrame, timeframe: str = "1m",
                               horizons=(1, 2, 5), payout_pct: float = 80.0,
                               warmup: int = 80, oos_start: float = 0.60,
                               min_samples: int = 100) -> Dict[str, Any]:
    """Compare 1/2/5 candle expiry horizons on the same OOS dataset."""
    return {
        "schema_version": 1,
        "timeframe": timeframe,
        "payout_pct_assumed": float(payout_pct),
        "expiry_comparison": {
            str(int(h)): walk_forward_report(
                df, timeframe, horizon=int(h), warmup=warmup,
                oos_start=oos_start, min_samples=min_samples,
                payout_pct=payout_pct,
            ) for h in horizons
        },
        "warning": "Offline candle simulation only; not a Quotex broker-verified result or proof of profitability.",
    }


def save_report(report: Dict[str, Any], path: str) -> None:
    Path(path).write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--timeframe", default="1m")
    ap.add_argument("--horizon", type=int, default=1)
    ap.add_argument("--output", default=None)
    ap.add_argument("--payout", type=float, default=80.0, help="Assumed payout percent for offline ROI only")
    ap.add_argument("--compare-expiries", action="store_true", help="Compare 1, 2 and 5 candle expiry horizons")
    ap.add_argument("--apply-to-engine", action="store_true", help="Explicitly publish eligible OOS rows to the live adaptive strategy evidence file")
    ap.add_argument("--confirm-otc-dataset", action="store_true", help="Confirm that the supplied CSV is genuine Quotex OTC candle history for the selected timeframe")
    args = ap.parse_args()
    if args.compare_expiries and args.apply_to_engine:
        ap.error("--apply-to-engine is supported only for a single-horizon walk-forward report")
    if args.apply_to_engine and not args.confirm_otc_dataset:
        ap.error("--apply-to-engine requires --confirm-otc-dataset; unverified CSVs must not influence live strategy ranking")
    data = _load(args.csv)
    if args.compare_expiries:
        report = walk_forward_expiry_report(data, args.timeframe, payout_pct=args.payout)
        output_path = args.output or "master_strategy_expiry_comparison.json"
        save_report(report, output_path)
    else:
        report = walk_forward_report(data, args.timeframe, args.horizon, payout_pct=args.payout)
        report["user_confirmed_otc_dataset"] = bool(args.confirm_otc_dataset)
        output_path = args.output or "master_strategy_walk_forward_report.json"
        save_report(report, output_path)
        if args.apply_to_engine:
            # Do not let an unqualified/small sample influence live adaptive ranking.
            eligible = {sid: row for sid, row in report["results"].items()
                        if row.get("eligible_for_adaptive_bonus") and row.get("oos_samples", 0) >= 100}
            engine_path = Path(__file__).resolve().parent / "master_strategy_performance.json"
            save_report(eligible, str(engine_path))
            print(f"Published {len(eligible)} eligible strategy rows to {engine_path.name}")
    print(json.dumps(report, indent=2))
