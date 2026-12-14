# UI/UX Review — Premium Dark + Teal

## Implemented in final review release
- Consistent premium dark navy + teal palette and responsive layouts for compact phones, common phone widths, tablets and desktop.
- Grouped drawer navigation (Workspace / Research / Tools & Account) and dashboard shortcuts for research pages.
- Header label changed from ambiguous `LIVE` to `MARKET DATA`; Demo/Live account mode remains separately labelled.
- Quotex connection status remains a separate live connectivity indicator.
- Analysis results now expose the last closed candle timestamp/age and fail closed when 1M market data is stale.
- All chart-facing controls and APIs use a fixed 1M chart timeframe. Expiry duration is separate.
- Backtesting Lab now clearly separates Factor/Indicator Backtest from Master Strategy Walk-Forward Backtest.
- Validation page no longer contains fake sample history rows; it loads persistent run history from the backend.
- Directional BUY/SELL accuracy values are no longer shown as `N/A`; only actual directional sample counts remain.
- Settings import, reset and restore have pre-action backups; confirmation prompts explain the backup behavior.
- Strategy Center keeps broker-correlated outcomes, paper outcomes and OOS evidence separate.

## Product behavior
- Auto Adaptive evaluates available playbooks for each OTC pair.
- My Strategy locks the chosen playbook across all pairs; no qualifying setup means WAIT.
- Exhaustion & Reversal is pinned as the featured strategy, not assumed to be the most profitable.
- Auto Scanner, Strategy Scanner and Manual Analyzer use the shared Master Engine decision.
- Existing legacy 13-factor vote is retained separately for comparison and diagnostics.
- Factor Backtest evaluates indicator/factor accuracy; Master Strategy Backtest evaluates playbooks using chronological walk-forward candle simulation.
- Master Strategy Backtest results do not automatically qualify for Adaptive Bonus.
- No order execution is introduced.

## Remaining external QA
- The current environment did not have Flask installed; HTTP route integration was not run here.
- Live Quotex login/WebSocket/order event flow was not available.
- Actual Android/iOS browser rendering, safe-area behavior and remote font/CDN availability need a deployed-device check.
- No strategy-specific independently verified OTC OOS performance dataset is bundled. No win-rate improvement is claimed.
