from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "market_analyzer/webapp/app.py").read_text(encoding="utf-8")
JS = (ROOT / "market_analyzer/webapp/static/app.js").read_text(encoding="utf-8")
HTML = (ROOT / "market_analyzer/webapp/templates/index.html").read_text(encoding="utf-8")
SETTINGS = (ROOT / "market_analyzer/webapp/settings_store.py").read_text(encoding="utf-8")


def test_web_analysis_exposes_only_requested_timeframes():
    assert 'TIMEFRAMES = ["1m", "2m", "3m"]' in APP
    assert 'allowed_timeframes = {"1m", "2m", "3m"}' in APP


def test_scanner_timeframes_are_user_selectable_and_persisted():
    assert '"enabled_timeframes": ["1m"]' in SETTINGS
    assert 'data-tf="1m"' in HTML
    assert 'data-tf="2m"' in HTML
    assert 'data-tf="3m"' in HTML
    assert 'enabled_timeframes: _ssSelectedTimeframes.length ? [..._ssSelectedTimeframes]' in JS


def test_entry_window_starts_after_candle_close_and_lasts_ten_seconds():
    assert 'result["candle_close_at"] = _next_boundary.isoformat()' in APP
    assert 'result["entry_window_start"] = _next_boundary.isoformat()' in APP
    assert 'result["entry_window_seconds"] = 10' in APP
    assert '_entry_end = (_next_boundary + timedelta(seconds=10))' in APP
    assert 'result["trade_duration_start"] = _entry_end.isoformat()' in APP
    assert 'result["trade_duration_end"] = (_entry_end + timedelta(seconds=_tf_secs))' in APP


def test_frontend_shows_pre_entry_entry_and_duration_phases():
    assert "Prepare ${signal}" in JS
    assert "TAKE ${signal}" in JS
    assert "Duration ·" in JS
    assert "data-entry-timing" in JS


def test_scanner_result_rendering_reconciles_existing_cards():
    assert 'function reconcileSignalRows(container, rows)' in JS
    assert 'container.insertBefore(row, target)' in JS
    assert 'const heroSignature = `${heroKey}|${heroData.confluence.confidence}|${heroData.entry_window_end || \'\'}`;' in JS


def test_live_market_fetch_has_timeout_and_keeps_loaded_results():
    assert "new AbortController()" in JS
    assert "setTimeout(() => controller.abort(), 12000)" in JS
    assert "if (!list.dataset.loaded) list.innerHTML" in JS
