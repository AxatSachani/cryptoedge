from datetime import UTC

from backend.app import main


def account(client, email="alice@example.com"):
    response = client.post("/api/auth/register", json={"email": email, "password": "correct-horse-battery"})
    assert response.status_code == 201
    return response.json()["access_token"]


def trade_payload(**overrides):
    payload = {
        "title": "BTC breakout",
        "symbol": "BTC/USDT",
        "direction": "LONG",
        "leverage": 10,
        "quantity": 0.01,
        "entry_price": 100000,
        "commission_rate": 0.04,
        "funding_rate": 0.01,
        "funding_periods": 1,
        "stop_losses": [99000, 98000],
        "targets": [102000, 105000],
        "include_entry_fee": True,
        "include_exit_fee": True,
        "include_funding": True,
        "notes": "plan",
        "exchange": "manual",
        "margin_mode": "isolated",
        "risk_amount": 10,
        "status": "OPEN",
        "actual_exit_price": None,
        "realized_pnl": None,
    }
    return payload | overrides


def fx_row():
    from datetime import datetime
    from types import SimpleNamespace

    return SimpleNamespace(base="USDT", quote="INR", rate=83.5, source="test", fetched_at=datetime.now(UTC))


def test_health_uses_database(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_and_trade_crud_with_user_isolation(client, monkeypatch):
    async def fake_refresh(db, force=False):
        return fx_row()

    monkeypatch.setattr(main, "refresh_fx", fake_refresh)
    alice = account(client)
    bob = account(client, "bob@example.com")
    assert (
        client.post(
            "/api/auth/register", json={"email": "ALICE@example.com", "password": "correct-horse-battery"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/auth/login", json={"email": "alice@example.com", "password": "wrong-password"}
        ).status_code
        == 401
    )
    assert client.get("/api/trades").status_code == 401

    response = client.post("/api/trades", json=trade_payload(), headers={"Authorization": f"Bearer {alice}"})
    assert response.status_code == 201
    trade_id = response.json()["id"]
    assert response.json()["usdt_inr_rate"] == 83.5
    assert len(client.get("/api/trades", headers={"Authorization": f"Bearer {alice}"}).json()) == 1
    assert (
        client.get(f"/api/trades/{trade_id}", headers={"Authorization": f"Bearer {bob}"}).status_code == 404
    )
    assert (
        client.put(
            f"/api/trades/{trade_id}",
            json=trade_payload(title="Updated"),
            headers={"Authorization": f"Bearer {bob}"},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/api/trades/{trade_id}", headers={"Authorization": f"Bearer {bob}"}).status_code
        == 404
    )

    analysis = client.get(f"/api/trades/{trade_id}/analysis", headers={"Authorization": f"Bearer {alice}"})
    assert analysis.status_code == 200
    assert len(analysis.json()["scenarios"]) == 4
    updated = client.put(
        f"/api/trades/{trade_id}",
        json=trade_payload(status="CLOSED", actual_exit_price=103000, realized_pnl=25),
        headers={"Authorization": f"Bearer {alice}"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "CLOSED"
    assert (
        client.get("/api/dashboard", headers={"Authorization": f"Bearer {alice}"}).json()["trade_count"] == 1
    )
    assert (
        client.delete(f"/api/trades/{trade_id}", headers={"Authorization": f"Bearer {alice}"}).status_code
        == 204
    )


def test_invalid_trade_and_position_sizing_validation(client):
    token = account(client)
    headers = {"Authorization": f"Bearer {token}"}
    assert client.post("/api/trades", json=trade_payload(entry_price=-1), headers=headers).status_code == 422
    for data in (
        {"entry": 0, "stop": 90, "risk_amount": 10, "leverage": 10},
        {"entry": 100, "stop": 100, "risk_amount": 10, "leverage": 10},
        {"entry": 100, "stop": 90, "risk_amount": -1, "leverage": 10},
        {"entry": 100, "stop": 90, "risk_amount": 10, "leverage": 0},
    ):
        assert client.post("/api/risk/position-size", json=data).status_code == 422


def test_fx_refresh_and_latest_are_cached_response_shape(client, monkeypatch):
    async def fake_refresh(db, force=False):
        return fx_row()

    monkeypatch.setattr(main, "refresh_fx", fake_refresh)
    latest = client.get("/api/fx/latest")
    assert latest.status_code == 200
    assert latest.json()["source"] == "test"
    assert client.post("/api/fx/refresh").status_code == 401
    token = account(client)
    refreshed = client.post("/api/fx/refresh", headers={"Authorization": f"Bearer {token}"})
    assert refreshed.status_code == 200
