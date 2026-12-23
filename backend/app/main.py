import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from .auth import current_user, hash_password, issue_token, verify_password
from .calculator import calculate_trade
from .config import settings
from .db import SessionLocal, get_db
from .exchanges import provider
from .fx import latest_fx, refresh_fx
from .models import FxRate, Trade, User
from .risk import position_size
from .schemas import (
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
async def fx_refresh(db: Session = Depends(get_db)):
    row = await refresh_fx(db, force=True)
    if row is None:
        raise HTTPException(503, "FX rate is temporarily unavailable")
    return row


@app.get("/api/fx/history", response_model=list[FxOut])
def fx_history(limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    return db.scalars(
        select(FxRate)
        .where(FxRate.base == "USDT", FxRate.quote == "INR")
        .order_by(desc(FxRate.fetched_at))
        .limit(limit)
    ).all()


@app.post("/api/auth/register", response_model=AuthOut, status_code=201)
def register(payload: AuthIn, db: Session = Depends(get_db)):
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
    user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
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
async def market_snapshot(exchange: str, symbol: str):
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
