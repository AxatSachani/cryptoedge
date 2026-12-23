from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Direction = Literal["LONG", "SHORT"]


# Symbols as people type them: BTC/USDT, BTCUSDT, ETH-PERP, BTCUSDT.P
SYMBOL_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9/._:-]{1,39}$"
MAX_PRICE = 1e12
MAX_LEVELS = 20

Price = Annotated[float, Field(gt=0, le=MAX_PRICE)]


class TradeIn(BaseModel):
    # JSON parsers accept Infinity and NaN; neither is a price, and both break every calculation.
    model_config = ConfigDict(allow_inf_nan=False)

    title: str = Field(default="Untitled Trade", min_length=1, max_length=160)
    symbol: str = Field(default="BTC/USDT", pattern=SYMBOL_PATTERN)
    direction: Direction
    leverage: float = Field(gt=0, le=1000)
    quantity: float = Field(gt=0, le=1e12)
    entry_price: Price
    commission_rate: float = Field(ge=0, le=100)
    funding_rate: float = Field(ge=-100, le=100)
    funding_periods: int = Field(ge=0, le=10000)
    stop_losses: list[Price] = Field(default_factory=list, max_length=MAX_LEVELS)
    targets: list[Price] = Field(default_factory=list, max_length=MAX_LEVELS)
    include_entry_fee: bool = True
    include_exit_fee: bool = True
    include_funding: bool = True
    notes: str | None = Field(default=None, max_length=5000)
    exchange: str = Field(default="manual", max_length=40)
    margin_mode: Literal["isolated", "cross"] = "isolated"
    risk_amount: float | None = Field(default=None, gt=0, le=1e15)
    status: Literal["OPEN", "CLOSED", "CANCELLED"] = "OPEN"
    actual_exit_price: Price | None = None
    realized_pnl: float | None = Field(default=None, ge=-1e15, le=1e15)


class TradeOut(BaseModel):
    """A stored trade as returned. Plain types: rows saved before a validation rule existed
    must still be readable."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    symbol: str
    direction: str
    leverage: float
    quantity: float
    entry_price: float
    commission_rate: float
    funding_rate: float
    funding_periods: int
    stop_losses: list[float]
    targets: list[float]
    include_entry_fee: bool
    include_exit_fee: bool
    include_funding: bool
    notes: str | None
    exchange: str
    margin_mode: str
    risk_amount: float | None
    status: str
    actual_exit_price: float | None
    realized_pnl: float | None
    # USDT's rate in the configured local currency when the trade was saved (see FX_PROVIDER_CURRENCY).
    usdt_inr_rate: float | None
    created_at: datetime
    updated_at: datetime


class FxOut(BaseModel):
    base: str
    quote: str
    rate: float
    source: str
    fetched_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DashboardOut(BaseModel):
    trade_count: int
    long_count: int
    short_count: int
    latest_fx: FxOut | None


class PositionSizeIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    entry: Price
    stop: Price
    risk_amount: float = Field(gt=0, le=1e15)
    leverage: float = Field(gt=0, le=1000)


class PositionSizeOut(BaseModel):
    quantity: float
    notional: float
    margin: float
    risk_amount: float
    stop_distance_pct: float


class MarketOut(BaseModel):
    exchange: str
    symbol: str
    last: float | None
    mark: float | None
    funding_rate: float | None
    funding_interval_hours: int | None
    maker_fee_pct: float | None
    taker_fee_pct: float | None


class AuthIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=200)


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 (the OAuth token type, not a secret)
    email: str
