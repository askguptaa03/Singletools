import asyncio
from collections import defaultdict
import importlib.util
import sys
import types

# The parser under test does not use CloudScraper; keep this isolated test
# runnable in lean CI images where the optional login helper dependency is absent.
if importlib.util.find_spec("cloudscraper") is None:
    sys.modules["cloudscraper"] = types.SimpleNamespace(create_scraper=lambda *a, **k: None)

from quotex.api_quotex.client import AsyncQuotexClient
from quotex.api_quotex.models import OrderStatus


class _NoopErrorMonitor:
    async def record_error(self, **kwargs):
        return None


def _bare_client():
    client = AsyncQuotexClient.__new__(AsyncQuotexClient)
    client._active_orders = {}
    client._order_results = {}
    client._pending_order_requests = {}
    client._server_order_index = {}
    client._request_id_to_server_id = {}
    client._event_callbacks = defaultdict(list)
    client._error_monitor = _NoopErrorMonitor()
    client.uid = 0
    client.enable_logging = False
    return client


def test_missing_profit_is_closed_unknown_not_fabricated_draw():
    client = _bare_client()
    asyncio.run(client._on_order_closed({
        "id": "broker-unknown", "asset": "EURUSD_otc", "amount": 1,
        "openTime": 1797163200, "closeTime": 1797163260,
        "openPrice": 1.1, "closePrice": 1.1,
    }))
    result = client._order_results["broker-unknown"]
    assert result.status == OrderStatus.CLOSED
    assert result.profit is None


def test_explicit_zero_profit_is_a_draw():
    client = _bare_client()
    asyncio.run(client._on_order_closed({
        "id": "broker-draw", "asset": "EURUSD_otc", "amount": 1,
        "openTime": 1797163200, "closeTime": 1797163260,
        "openPrice": 1.1, "closePrice": 1.1, "profit": 0,
    }))
    result = client._order_results["broker-draw"]
    assert result.status == OrderStatus.DRAW
    assert result.profit == 0.0
