import asyncio

from backend.app.exchanges import BinancePublicProvider, provider


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeBinanceClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get(self, url, params):
        if url.endswith("/ticker/price"):
            return FakeResponse({"price": "123.5"})
        return FakeResponse({"markPrice": "123.4", "lastFundingRate": "0.0001"})


def test_binance_provider_maps_public_futures_market_data(monkeypatch):
    monkeypatch.setattr("backend.app.exchanges.httpx.AsyncClient", lambda timeout: FakeBinanceClient())
    snapshot = asyncio.run(BinancePublicProvider().snapshot("BTC/USDT"))
    assert snapshot.exchange == "Binance"
    assert snapshot.symbol == "BTC/USDT"
    assert snapshot.last == 123.5
    assert snapshot.mark == 123.4
    assert snapshot.funding_rate == 0.0001
    assert snapshot.funding_interval_hours == 8


def test_exchange_registry_constructs_provider():
    assert isinstance(provider("binance"), BinancePublicProvider)
