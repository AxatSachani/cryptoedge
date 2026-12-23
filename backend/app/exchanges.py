import asyncio
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass
class MarketSnapshot:
    exchange: str
    symbol: str
    last: float | None
    mark: float | None
    funding_rate: float | None
    funding_interval_hours: int | None
    maker_fee_pct: float | None
    taker_fee_pct: float | None


class ExchangeProvider(Protocol):
    async def snapshot(self, symbol: str) -> MarketSnapshot: ...


class BinancePublicProvider:
    base = "https://fapi.binance.com"
    name = "Binance"

    async def snapshot(self, symbol: str) -> MarketSnapshot:
        s = symbol.replace("/", "").upper()
        async with httpx.AsyncClient(timeout=8) as client:
            price, mark = await asyncio.gather(
                client.get(f"{self.base}/fapi/v1/ticker/price", params={"symbol": s}),
                client.get(f"{self.base}/fapi/v1/premiumIndex", params={"symbol": s}),
            )
        price.raise_for_status()
        mark.raise_for_status()
        p = price.json()
        m = mark.json()
        return MarketSnapshot(
            self.name,
            symbol,
            float(p["price"]),
            float(m["markPrice"]),
            float(m["lastFundingRate"]),
            8,
            None,
            None,
        )


PROVIDERS = {"binance": BinancePublicProvider}


def provider(name: str) -> ExchangeProvider:
    try:
        return PROVIDERS[name.lower()]()
    except KeyError:
        raise ValueError(f"Unsupported exchange: {name}") from None
