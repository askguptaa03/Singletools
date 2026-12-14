# SignalPro optimization notes — December 2026

## Changes in this build

- Normalized filter-score inputs before grading: direction/volatility/MTF labels are case-insensitive; ADX, ATR%, payout and SR distance values accept finite numeric scalars/strings; invalid numeric values remain unavailable instead of raising or being silently treated as valid.
- Fixed strict boolean identity handling for Support/Resistance `safe_entry`. NumPy/provider boolean scalars are now interpreted correctly rather than failing the mandatory SR gate simply because they are not the Python singleton `True`.
- Kept the existing score weights, score bands, mandatory gates, scanner thresholds and signal-generation rules intact. No score inflation or relaxation of trade gates was introduced without historical out-of-sample evidence.
- Added mobile layout hardening: narrower viewport spacing, single-column cards, legible score breakdowns, safer form sizing/tap targets, safe-area spacing, horizontal overflow handling, focus visibility and reduced-motion support.
- Added regression tests for string-valued inputs, lowercase labels, NumPy booleans and invalid numeric data.

## Validation

- Python compileall: passed.
- JavaScript syntax check (`node --check`): passed.
- Focused scoring/master-engine tests: 13 passed.
- Standard pytest-discoverable tests (excluding legacy script-style tests that call `sys.exit()` at import): 24 passed.

## Important limitations / next calibration step

`master_strategy_performance.json` is empty in the supplied project. Therefore there is no trustworthy strategy-specific out-of-sample record from which to tune thresholds or claim a higher win rate. Live Quotex connectivity and actual mobile browser rendering also require testing in the user's deployment environment. This build intentionally preserves the existing thresholds and hard gates until sufficient clean historical/live journal data is available for walk-forward calibration.

## Final optimization pass — workspace UI and score transparency

- Added an additive `observed_score` diagnostic: it normalizes points over scoring inputs that were actually available. The original `filter_score`, `mandatory_pass`, scanner ranking, and signal gates are unchanged. The UI shows raw score, observed-input score, and data coverage together so a high normalized value at low coverage is not mistaken for a reliable setup.
- Refreshed the legacy Auto Scanner, Manual Analyzer, and Smart Scanner page headers and workspace hierarchy to visually match the newer home dashboard.
- Manual Analyzer now uses a two-column desktop workspace (results/evidence beside a sticky configuration panel) and a stacked mobile layout with result-first flow, larger controls, and clearer asset selection.
- Smart Scanner control areas and score diagnostics receive responsive layouts; existing element IDs and API wiring are preserved.
- Added regression assertions for observed-score behavior with zero, partial, and full data coverage.

### UI review findings

- The home dashboard is visually newer than the legacy scanner/analyzer pages; this pass closes much of that visual gap without replacing their tested behavior.
- The Auto Scanner (`view-scanner`) and Smart Scanner (`page-smart-scanner`) are separate workflows. Their labels and controls should remain distinct: Auto Scanner is the opt-in client polling view; Smart Scanner operates the shared backend scanner with Start/Pause/Resume/Stop.
- The analyzer currently reports a score and breakdown but has no project-provided, populated strategy performance history. A higher win rate cannot be claimed or calibrated until sufficient verified outcomes are recorded and evaluated out-of-sample.
- Browser/device screenshots, live Quotex connectivity, and a full Flask HTTP integration run still require the deployment environment; they are not represented as passed here.

## Advanced Strategy Engine + Premium UI implementation

- Unified the Auto Scanner, server Strategy Scanner and Manual Analyzer on the existing shared `master_engine.analyze()` playbook layer. In Auto Adaptive / My Strategy modes, the playbook result is now the primary signal consumed by scanner ranking and the analyzer; the legacy 13-factor vote is preserved separately as `legacy_confluence` for comparison.
- Added explicit Auto Adaptive and My Strategy modes. My Strategy fails closed to WAIT when no valid strategy is selected. Strategy selection and quality mode are persisted in `webapp/settings.json`.
- Featured Exhaustion & Reversal in the selector and made its playbook more conservative: it requires an extended move at a range/structure extreme, an exhaustion/rejection candle, and a closed candle confirming the reversal direction. RSI is supporting evidence only.
- Tightened adaptive historical ranking: only explicitly `eligible_for_adaptive_bonus` OOS rows with at least 100 samples and a matching timeframe can influence strategy selection. Missing data means zero bonus.
- Set the product's scanner and Manual Analyzer chart timeframe to 1M. Expiry duration remains separate from chart timeframe.
- Added Strategy Center: verified broker settlement correlations, user-marked paper outcomes, and visible evidence caveats are kept separate. Paper outcomes never count as broker-verified or OOS results.
- Added verified loss-streak pause protection for the server Strategy Scanner and client Auto Scanner. The server scanner pauses immediately on status polling; the client scanner stops before its next cycle. Only consecutive verified Quotex order-close events trigger the default 3-loss pause; recommendation-only and user-marked paper outcomes do not.
- Added Premium Dark + Teal styling and responsive workspace layouts, including compact 320px Android widths, safe-area spacing, larger touch targets, visible focus states and reduced-motion handling.

## Final validation for this pass
- Python compilation: passed.
- JavaScript syntax (`node --check`): passed.
- Jinja template syntax: passed.
- Selected automated tests: 29 passed.
- The complete pytest discovery run is not clean in the supplied project because multiple pre-existing script-style test modules call `sys.exit()` during import. Those tests are not pytest collection-safe; the selected normal pytest suite was run separately.
- Flask HTTP integration could not be run in this environment because Flask is not installed here. Live Quotex and real Android browser/device tests also remain deployment-side validation tasks.

No higher win rate is claimed. The supplied `master_strategy_performance.json` remains empty; strategy profitability requires verified OTC data and independent out-of-sample/walk-forward validation.
