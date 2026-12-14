# Final GitHub Replacement Manifest

This manifest is computed by comparing the final consolidated project with the originally uploaded `Singletools-main (4).zip`. It includes all earlier changes in this chat plus the final review implementation.

## Replace existing files
- `Quotex/.gitignore`
- `Quotex/market_analyzer/analyzer.py`
- `Quotex/market_analyzer/config.py`
- `Quotex/market_analyzer/master_engine.py`
- `Quotex/market_analyzer/webapp/app.py`
- `Quotex/market_analyzer/webapp/settings_store.py`
- `Quotex/market_analyzer/webapp/signal_journal_store.py`
- `Quotex/market_analyzer/webapp/static/app.js`
- `Quotex/market_analyzer/webapp/static/style.css`
- `Quotex/market_analyzer/webapp/templates/index.html`
- `Quotex/tests/test_filter_score_data_coverage.py`
- `Quotex/tests/test_signal_journal_store.py`

## Add new files
- `Quotex/AUTOMATIC_PERFORMANCE_COLLECTOR.md`
- `Quotex/FINAL_REVIEW_IMPLEMENTATION.md`
- `Quotex/OPTIMIZATION_NOTES_2026-12.md`
- `Quotex/REPLACEMENT_FILE_MANIFEST.md`
- `Quotex/STRATEGY_ENGINE_IMPLEMENTATION.md`
- `Quotex/docs/AUTOMATIC_PERFORMANCE_COLLECTOR.md`
- `Quotex/docs/UI_UX_REVIEW.md`
- `Quotex/market_analyzer/webapp/master_strategy_backtest_engine.py`
- `Quotex/market_analyzer/webapp/paper_trading_store.py`
- `Quotex/tests/test_filter_score_input_normalization.py`
- `Quotex/tests/test_master_strategy_backtest_engine.py`
- `Quotex/tests/test_paper_trading_store.py`
- `Quotex/tests/test_shared_strategy_engine_modes.py`
- `Quotex/tests/test_strategy_engine_settings.py`

## Repository-root note
If the GitHub repository root is already the `Quotex/` directory, remove the leading `Quotex/` from every path above.

## Do not commit runtime data
Do not upload generated `settings.json`, `settings.json.backups`, `signal_journal.json`, `broker_order_journal.json`, `paper_trades.json`, `validation_history.json`, `learning_history.json`, or `ai_health_history.json`. These are local runtime state, not source files. The application recreates them as needed. `master_strategy_performance.json` is a separate strategy-evidence file; only use independently verified OOS evidence there.
