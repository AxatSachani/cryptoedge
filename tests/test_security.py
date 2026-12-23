"""Sign-in limits, registration switch, input bounds and signed-in-only endpoints."""

import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.app import fx, main
from backend.app.db import Base
from backend.app.models import FxRate
from backend.app.ratelimit import FailureLimiter
from tests.test_api import account, trade_payload

PASSWORD = "correct-horse-battery"


@pytest.fixture(autouse=True)
def fresh_limiter(monkeypatch):
    monkeypatch.setattr(main, "login_failures", FailureLimiter(3, 900))


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_repeated_failed_sign_ins_are_refused_until_the_window_passes(client):
    account(client, "carol@example.com")
    for _ in range(3):
        assert login(client, "carol@example.com", "wrong-password").status_code == 401
    blocked = login(client, "carol@example.com", PASSWORD)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0
    # Other addresses are unaffected.
    account(client, "dave@example.com")
    assert login(client, "dave@example.com", PASSWORD).status_code == 200


def test_unknown_addresses_count_as_failures_too(client):
    for _ in range(3):
        assert login(client, "nobody@example.com", PASSWORD).status_code == 401
    assert login(client, "nobody@example.com", PASSWORD).status_code == 429


def test_a_successful_sign_in_clears_earlier_failures(client):
    account(client, "erin@example.com")
    for _ in range(2):
        login(client, "erin@example.com", "wrong-password")
    assert login(client, "erin@example.com", PASSWORD).status_code == 200
    for _ in range(2):
        login(client, "erin@example.com", "wrong-password")
    assert login(client, "erin@example.com", PASSWORD).status_code == 200


def test_limiter_forgets_failures_older_than_the_window():
    now = [1000.0]
    limiter = FailureLimiter(2, 60, clock=lambda: now[0])
    limiter.record_failure("a")
    limiter.record_failure("a")
    assert limiter.retry_after("a") == pytest.approx(60)
    now[0] += 61
    assert limiter.retry_after("a") is None


def test_registration_can_be_closed(client, monkeypatch):
    monkeypatch.setattr(main.settings, "registration_open", False)
    response = client.post("/api/auth/register", json={"email": "new@example.com", "password": PASSWORD})
    assert response.status_code == 403


def test_inactive_accounts_cannot_sign_in(client):
    account(client, "frank@example.com")
    db = next(client.app.dependency_overrides[main.get_db]())
    user = db.query(main.User).filter_by(email="frank@example.com").one()
    user.is_active = False
    db.commit()
    assert login(client, "frank@example.com", PASSWORD).status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        {"quantity": "Infinity"},
        {"entry_price": "NaN"},
        {"targets": [101000] * 21},
        {"stop_losses": [-5]},
        {"symbol": "BTC USDT; DROP"},
        {"entry_price": 1e13},
    ],
    ids=["infinite-quantity", "nan-price", "too-many-targets", "negative-stop", "bad-symbol", "huge-price"],
)
def test_trades_with_unusable_numbers_are_rejected(client, overrides):
    token = account(client)
    body = trade_payload(**overrides)
    # Send Infinity/NaN as the bare JSON literals a client could send, not as strings.
    text = json.dumps(body).replace('"Infinity"', "Infinity").replace('"NaN"', "NaN")
    response = client.post(
        "/api/trades",
        content=text,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_market_data_needs_a_session_and_a_valid_symbol(client):
    assert client.get("/api/market/binance/BTCUSDT").status_code == 401
    token = account(client)
    response = client.get("/api/market/binance/..%2F..%2Fadmin", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 400


def test_forced_refresh_reuses_a_rate_younger_than_a_minute(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'fx.db'}")
    Base.metadata.create_all(engine)

    def no_network(*args, **kwargs):
        raise AssertionError("the provider must not be called")

    monkeypatch.setattr(fx.httpx, "AsyncClient", no_network)
    with Session(engine) as db:
        recent = datetime.now(UTC) - timedelta(seconds=10)
        db.add(
            FxRate(base="USDT", quote=main.settings.fx_quote, rate=90.0, source="cached", fetched_at=recent)
        )
        db.commit()
        assert asyncio.run(fx.refresh_fx(db, force=True)).rate == 90.0
    engine.dispose()


def test_rates_are_stored_and_read_in_the_configured_currency(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'fx-eur.db'}")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(main.settings, "fx_provider_currency", "eur")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"tether": {"eur": 0.92}}

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(main.settings, "fx_provider_asset", "tether")
    monkeypatch.setattr(fx.httpx, "AsyncClient", lambda timeout: Client())
    with Session(engine) as db:
        row = asyncio.run(fx.refresh_fx(db, force=True))
        assert (row.base, row.quote, row.rate) == ("USDT", "EUR", 0.92)
        assert fx.latest_fx(db).quote == "EUR"
    engine.dispose()
