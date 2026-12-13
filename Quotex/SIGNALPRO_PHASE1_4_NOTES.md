# SignalPro Phases 1–4 Update

## Implemented

1. **Timeframe scope**
   - SignalPro UI/API timeframe choices are now `30s`, `1m`, `2m`, `3m`, and `5m`.
   - The default multi-timeframe scan set is `1m`, `2m`, `3m`, and `5m`.
   - No 4-minute timeframe or synthetic 4-minute candle aggregation was added.
   - Existing Quotex candle intervals are reused; this update does not fabricate candle data.

2. **Continuous all-OTC scanning**
   - Existing live OTC asset discovery and cycle-boundary refresh are retained.
   - The default scanner idle interval is 30 seconds; if a full scan cycle takes longer, the next cycle starts after the current one completes.
   - Existing sequential fetching, manual-analysis priority, pause/resume, and failure recovery are preserved.

3. **Strong-signal threshold**
   - Strong browser alerts use a configurable-in-code threshold of 85/100 confidence.
   - This is a software filter score, not an 85% win probability.

4. **Assisted entry notifications**
   - Browser notifications are requested only after the user explicitly presses Start.
   - Only BUY/SELL results at or above the strong threshold are notified.
   - Notifications are deduplicated by asset, timeframe, direction, and candle update timestamp.
   - No order-placement or auto-trading behavior was added.

## Important compatibility limitation: sub-30-second expiry

The uploaded project currently defines `API_LIMITS["min_duration"] = 30` seconds in `quotex/api_quotex/constants.py`, and `client.py` rejects order durations below that value. Therefore 5s, 10s, and 15s trade expiries have **not** been enabled or represented as working trade choices in this update. The chart timeframe `30s` is separate from an order expiry. Do not lower the client-side limit until the live Quotex account/API behavior is independently verified.

## Validation performed

- Python `compileall`: passed.
- Node.js syntax check for `webapp/static/app.js`: passed.
- `test_phase15_scanner_refresh.py`: 25 passed, 0 failed.
- `test_phase16_expiry_and_ui.py`: 58 passed, 0 failed.
- `test_phase16_expiry_notifications.py`: 67 passed, 0 failed (updated to assert the newly requested notification behavior).
- `test_phase15_scanner_investigation.py`: 32 passed, 0 failed.
- `test_phase_8_6.py`: 51 passed, 0 failed.
- A legacy `test_phase_10_1.py` has 1 failing assertion on both the original uploaded ZIP and this updated copy (it expects an old 10-factor implementation while the project has 13 factors).
- A legacy `test_phase_10_4_p0_stability.py` has 5 failures on both the original uploaded ZIP and this updated copy; these are pre-existing and unrelated to this update.
- The full `pytest` collection is not compatible with this repository's self-executing test scripts (one calls `sys.exit()` during collection), so targeted scripts were run directly.

Live Quotex connectivity, credentials, account permissions, and broker-side expiry availability cannot be verified in this offline code-validation environment.
