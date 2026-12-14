# User-requested scanner and interface fixes

This update keeps the existing analysis-only architecture and applies focused changes:

- Web Manual Analyzer and Smart Scanner support selectable 1M, 2M and 3M timeframes.
- Scanner settings persist the selected timeframes; the server no longer forces the scanner back to 1M.
- Scan frequency remains a separate setting (30s, 60s, 120s, 180s or 300s).
- Signal timing now exposes the current candle close, a 10-second pre-entry alert point, a 10-second entry window after candle close, and a duration countdown window after the entry window.
- The duration countdown is guidance based on the selected chart timeframe. It is not confirmation of a broker order or actual broker expiry; this project does not place trades.
- Auto Scanner result rows are reconciled by asset/timeframe so unchanged cards remain mounted instead of replacing the full list on each update.
- Manual Analyzer keeps the last completed result visible while a new request is loading.
- Live Markets uses a bounded 12-second request timeout and does not clear already-loaded prices during a refresh failure.
- BUY/SELL direction and eligibility are labeled more clearly (TRADE READY / WATCH / NOT ELIGIBLE).

## Validation performed

- Python syntax compilation: all 88 Python files passed.
- JavaScript syntax check: passed.
- `tests/test_user_requested_scanner_timing.py` and `tests/test_strategy_engine_settings.py`: 7 passed.
- `tests/test_phase15_scanner_refresh.py`: 25 passed.
- `tests/test_phase16_expiry_and_ui.py`: 60 passed.

Live Quotex, real browser/mobile rendering and deployment integration were not verifiable in this environment. Please verify these against a connected Quotex session before relying on signal timing. No trade execution was added.
