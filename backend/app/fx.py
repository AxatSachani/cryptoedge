import logging
import math
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from .config import settings
from .models import FxRate

logger = logging.getLogger(__name__)

BASE = "USDT"
# A forced refresh (the refresh button) still reuses a rate this recent, so repeated clicks
# can't hammer the provider or fill the table.
MIN_FORCED_REFRESH = timedelta(seconds=60)


async def refresh_fx(db: Session, force: bool = False):
    latest = db.scalar(
        select(FxRate)
        .where(FxRate.base == BASE, FxRate.quote == settings.fx_quote)
        .order_by(desc(FxRate.fetched_at))
    )
    now = datetime.now(UTC)
    if latest:
        fetched = latest.fetched_at
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=UTC)
        fresh_for = MIN_FORCED_REFRESH if force else timedelta(hours=settings.fx_refresh_hours)
        if now - fetched < fresh_for:
            return latest

    params = {"ids": settings.fx_provider_asset, "vs_currencies": settings.fx_provider_currency}
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(settings.fx_provider_url, params=params)
            r.raise_for_status()
            payload = r.json()
            rate = float(payload[settings.fx_provider_asset][settings.fx_provider_currency])
            if not math.isfinite(rate) or rate <= 0:
                raise ValueError("FX provider returned an invalid rate")
            row = FxRate(base=BASE, quote=settings.fx_quote, rate=rate, source="CoinGecko", fetched_at=now)
            db.add(row)
            db.commit()
            db.refresh(row)
            return row
    except Exception:
        db.rollback()
        logger.exception("FX refresh failed")
        if latest:
            return latest
        return None


def latest_fx(db: Session):
    return db.scalar(
        select(FxRate)
        .where(FxRate.base == BASE, FxRate.quote == settings.fx_quote)
        .order_by(desc(FxRate.fetched_at))
    )
