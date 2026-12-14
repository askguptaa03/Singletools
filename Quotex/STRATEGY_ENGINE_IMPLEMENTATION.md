# Singletools Advanced Strategy Engine — implementation notes

## Product configuration
- Scanner modes: `adaptive` (Auto Adaptive) and `selected-strategy` (My Strategy).
- Featured strategy: `exhaustion_reversal` (Exhaustion & Reversal).
- Chart timeframe for Auto Scanner, Strategy Scanner and Manual Analyzer UI: `1m`.
- Theme: Premium Dark + Teal; responsive layout targets 320px+ phones, tablets and desktop.

## Shared engine
`market_analyzer/master_engine.py` remains the single playbook implementation. The client Auto Scanner, server Strategy Scanner and Manual Analyzer all call the existing `/api/signal` pipeline, which calls `master_engine.analyze()`. The shared mode and strategy selection are persisted in `webapp/settings.json` under `strategy_engine`.

- Auto Adaptive evaluates eligible playbooks for each asset.
- My Strategy evaluates only the selected playbook; absent/invalid selection fails closed to WAIT.
- Exhaustion & Reversal is featured in the selector. Its playbook requires an extended move at a relevant extreme, an exhaustion/rejection candle, and a closed candle in the reversal direction. RSI is supporting evidence, not a stand-alone reversal trigger.

## Performance evidence
- Evidence score is not win probability.
- `master_strategy_performance.json` is the only source for adaptive OOS bonuses. No eligible data means zero bonus.
- Strategy Center separates broker-settlement correlations from manually marked paper outcomes.
- Broker outcomes are verified from Quotex order-close events, but matching a broker order to a signal is automatic correlation and not user-confirmed attribution.
- Paper results are user-marked and must never be represented as broker verified or independent OOS evidence.
- No higher win rate is claimed by this release.

## Risk protection
Smart Scanner checks the recent verified Quotex order-close journal. If the consecutive verified loss streak reaches the configured limit (default 3), the server Strategy Scanner is paused and the client Auto Scanner stops before its next scan cycle. Unverified recommendations and user-marked paper outcomes do not trigger this protection.

## Run tests
From `Quotex/`:

```bash
python -m pytest -q
```

## Notes
This remains an analysis-only application. It does not place Quotex orders. The UI's 1M chart timeframe is distinct from the selected expiry duration. Live OTC data quality and deployment-browser rendering must still be checked in the user's actual Quotex session and hosting environment.

## Exact implementation paths
Modified:
- `market_analyzer/master_engine.py`
- `market_analyzer/webapp/app.py`
- `market_analyzer/webapp/settings_store.py`
- `market_analyzer/webapp/static/app.js`
- `market_analyzer/webapp/static/style.css`
- `market_analyzer/webapp/templates/index.html`
- `docs/UI_UX_REVIEW.md`

Added:
- `market_analyzer/webapp/paper_trading_store.py`
- `tests/test_shared_strategy_engine_modes.py`
- `tests/test_paper_trading_store.py`
- `tests/test_strategy_engine_settings.py`
- `STRATEGY_ENGINE_IMPLEMENTATION.md`

## Automatic broker-performance collection

`market_analyzer/webapp/signal_journal_store.py` now rebuilds
`market_analyzer/master_strategy_performance.json` automatically:

- On application startup, it reconstructs the derived performance summary from
  the persistent signal and broker-order journals.
- Every Quotex `order_closed` event triggers an atomic refresh.
- Only verified WIN/LOSS/DRAW settlements from a uniquely matched
  `order_opened` + `order_closed` pair are counted. Matching requires the exact
  entry window, asset, direction, and expiry duration.
- Counts are deduplicated by broker order ID and aggregated by strategy and
  strategy + OTC pair. Wins, losses, draws, observed win rate, and observed
  broker profit are stored under `broker_observed`.
- Existing offline walk-forward evidence is preserved under `results`.
  Live broker correlations are deliberately not relabeled as OOS evidence and
  do not activate the adaptive performance bonus. Signal attribution remains
  an automatic correlation, not proof that a user placed an order because of
  the recommendation.

The collector is read-only: it observes existing Quotex events and does not
place, modify, or close orders. Runtime JSON journals are generated locally and
should not be committed to Git.
