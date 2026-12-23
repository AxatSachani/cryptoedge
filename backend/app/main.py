import asyncio
import logging
import math
import re
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from .auth import DUMMY_PASSWORD_HASH, current_user, hash_password, issue_token, verify_password
from .calculator import calculate_trade
from .config import settings
from .db import SessionLocal, get_db
from .exchanges import provider
from .fx import latest_fx, refresh_fx
from .models import FxRate, Trade, User
from .ratelimit import FailureLimiter
from .risk import position_size
from .schemas import (
    SYMBOL_PATTERN,
    AuthIn,
    AuthOut,
    DashboardOut,
    FxOut,
    MarketOut,
    PositionSizeIn,
    PositionSizeOut,
    TradeIn,
    TradeOut,
)

logger = logging.getLogger(__name__)

login_failures = FailureLimiter(settings.login_max_failures, settings.login_window_minutes * 60)


async def fx_loop():
    while True:
        try:
            db = SessionLocal()
            try:
                await refresh_fx(db)
            finally:
                db.close()
        except Exception:
            logger.exception("Background FX refresh failed")
        await asyncio.sleep(max(300, settings.fx_refresh_hours * 3600))


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting CryptoEdge API")
    task = asyncio.create_task(fx_loop()) if settings.fx_background_refresh_enabled else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        logger.info("Stopped CryptoEdge API")


app = FastAPI(title="CryptoEdge API", version="1.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _printable(value):
    """Validation errors echo the input back; Infinity and NaN can't be written as JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {key: _printable(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_printable(item) for item in value]
    return value


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": _printable(jsonable_encoder(exc.errors()))})


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "version": app.version}


@app.get("/api/fx/latest", response_model=FxOut)
async def fx_latest(db: Session = Depends(get_db)):
    row = await refresh_fx(db)
    if row is None:
        raise HTTPException(503, "FX rate is temporarily unavailable")
    return row


@app.post("/api/fx/refresh", response_model=FxOut)
async def fx_refresh(db: Session = Depends(get_db), _user=Depends(current_user)):
    row = await refresh_fx(db, force=True)
    if row is None:
        raise HTTPException(503, "FX rate is temporarily unavailable")
    return row


@app.get("/api/fx/history", response_model=list[FxOut])
def fx_history(limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    return db.scalars(
        select(FxRate)
        .where(FxRate.base == "USDT", FxRate.quote == settings.fx_quote)
        .order_by(desc(FxRate.fetched_at))
        .limit(limit)
    ).all()


@app.post("/api/auth/register", response_model=AuthOut, status_code=201)
def register(payload: AuthIn, db: Session = Depends(get_db)):
    if not settings.registration_open:
        raise HTTPException(403, "Registration is closed on this server")
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"access_token": issue_token(user.id), "email": user.email}


@app.post("/api/auth/login", response_model=AuthOut)
def login(payload: AuthIn, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    retry_after = login_failures.retry_after(email)
    if retry_after is not None:
        raise HTTPException(
            429,
            "Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(math.ceil(retry_after))},
        )
    user = db.scalar(select(User).where(User.email == email))
    # Always check a password, so unknown addresses fail as slowly as wrong passwords.
    password_ok = verify_password(payload.password, user.password_hash if user else DUMMY_PASSWORD_HASH)
    if not user or not password_ok or not user.is_active:
        login_failures.record_failure(email)
        raise HTTPException(401, "Invalid credentials")
    login_failures.reset(email)
    return {"access_token": issue_token(user.id), "email": user.email}


@app.get("/api/trades", response_model=list[TradeOut])
def list_trades(
    limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db), user=Depends(current_user)
):
    return db.scalars(
        select(Trade).where(Trade.user_id == user.id).order_by(desc(Trade.updated_at)).limit(limit)
    ).all()


@app.get("/api/trades/{trade_id}", response_model=TradeOut)
def get_trade(trade_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    row = db.get(Trade, trade_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Trade not found")
    return row


@app.post("/api/trades", response_model=TradeOut, status_code=201)
async def create_trade(payload: TradeIn, db: Session = Depends(get_db), user=Depends(current_user)):
    fx = await refresh_fx(db)
    row = Trade(**payload.model_dump(), user_id=user.id, usdt_inr_rate=fx.rate if fx else None)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@app.put("/api/trades/{trade_id}", response_model=TradeOut)
async def update_trade(
    trade_id: int, payload: TradeIn, db: Session = Depends(get_db), user=Depends(current_user)
):
    row = db.get(Trade, trade_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Trade not found")
    for k, v in payload.model_dump().items():
        setattr(row, k, v)
    fx = await refresh_fx(db)
    row.usdt_inr_rate = fx.rate if fx else row.usdt_inr_rate
    db.commit()
    db.refresh(row)
    return row


@app.delete("/api/trades/{trade_id}", status_code=204)
def delete_trade(trade_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    row = db.get(Trade, trade_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Trade not found")
    db.delete(row)
    db.commit()


@app.get("/api/trades/{trade_id}/analysis")
def analysis(trade_id: int, db: Session = Depends(get_db), user=Depends(current_user)):
    row = db.get(Trade, trade_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Trade not found")
    result = calculate_trade(row)
    result["usdt_inr_rate"] = row.usdt_inr_rate
    return result


@app.post("/api/risk/position-size", response_model=PositionSizeOut)
def position_size_endpoint(payload: PositionSizeIn):
    try:
        return position_size(payload.entry, payload.stop, payload.risk_amount, payload.leverage).__dict__
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/market/{exchange}/{symbol:path}", response_model=MarketOut)
async def market_snapshot(exchange: str, symbol: str, _user=Depends(current_user)):
    # Signed-in only: this calls the exchange from the server, so it must not be an open proxy.
    if not re.fullmatch(SYMBOL_PATTERN, symbol):
        raise HTTPException(400, "Invalid symbol")
    try:
        return await provider(exchange).snapshot(symbol)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception:
        logger.exception("Market provider request failed", extra={"exchange": exchange, "symbol": symbol})
        raise HTTPException(502, "Market provider is temporarily unavailable") from None


@app.get("/api/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), user=Depends(current_user)):
    trades = db.scalars(select(Trade).where(Trade.user_id == user.id)).all()
    fx = latest_fx(db)
    return {
        "trade_count": len(trades),
        "long_count": sum(t.direction == "LONG" for t in trades),
        "short_count": sum(t.direction == "SHORT" for t in trades),
        "latest_fx": fx,
    }
