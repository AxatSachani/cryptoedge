import asyncio
from datetime import datetime, timezone

import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app import fx
from backend.app.db import Base
from backend.app.models import FxRate


class FailedFxClient:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get(self, *args, **kwargs):
        raise httpx.ConnectError("provider unavailable")


def test_provider_failure_uses_last_valid_rate_and_keeps_app_available(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'fx.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(fx.httpx, "AsyncClient", lambda timeout: FailedFxClient())
    with Session(engine) as db:
        saved = FxRate(base="USDT", quote="INR", rate=83.25, source="cached", fetched_at=datetime.now(timezone.utc))
        db.add(saved)
        db.commit()
        latest = asyncio.run(fx.refresh_fx(db, force=True))
        assert latest is not None
        assert latest.rate == 83.25
        assert latest.source == "cached"
    engine.dispose()


def test_provider_failure_without_cache_returns_unavailable_not_exception(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'fx-empty.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(fx.httpx, "AsyncClient", lambda timeout: FailedFxClient())
    with Session(engine) as db:
        assert asyncio.run(fx.refresh_fx(db, force=True)) is None
        assert db.query(FxRate).count() == 0
    engine.dispose()
