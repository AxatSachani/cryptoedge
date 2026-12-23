from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Direction = Literal["LONG", "SHORT"]


class TradeIn(BaseModel):
    title: str = Field(default="Untitled Trade", min_length=1, max_length=160)
    symbol: str = Field(default="BTC/USDT", min_length=2, max_length=40)
    direction: Direction
    leverage: float = Field(gt=0, le=1000)
    quantity: float = Field(gt=0)
    entry_price: float = Field(gt=0)
    commission_rate: float = Field(ge=0, le=100)
    funding_rate: float = Field(ge=-100, le=100)
    funding_periods: int = Field(ge=0, le=10000)
    stop_losses: list[float] = Field(default_factory=list)
    targets: list[float] = Field(default_factory=list)
    include_entry_fee: bool = True
    include_exit_fee: bool = True
    include_funding: bool = True
    notes: str | None = Field(default=None, max_length=5000)
    exchange: str = Field(default="manual", max_length=40)
    margin_mode: Literal["isolated", "cross"] = "isolated"
    risk_amount: float | None = Field(default=None, gt=0)
    status: Literal["OPEN", "CLOSED", "CANCELLED"] = "OPEN"
    actual_exit_price: float | None = Field(default=None, gt=0)
    realized_pnl: float | None = None


class TradeOut(TradeIn):
    id: int
    usdt_inr_rate: float | None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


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
    entry: float = Field(gt=0)
    stop: float = Field(gt=0)
    risk_amount: float = Field(gt=0)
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
