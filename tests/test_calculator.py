from types import SimpleNamespace

import pytest

from backend.app.calculator import calculate_trade


def trade(direction="LONG", **overrides):
    values = dict(
        direction=direction,
        entry_price=100.0,
        quantity=2.0,
        leverage=10.0,
        commission_rate=0.0,
        funding_rate=0.0,
        funding_periods=0,
        include_entry_fee=True,
        include_exit_fee=True,
        include_funding=True,
        stop_losses=[90.0, 95.0],
        targets=[110.0, 120.0],
    )
    values.update(overrides)
    return SimpleNamespace(**values)


@pytest.mark.parametrize(
    ("direction", "stops", "targets", "expected_stop", "expected_target"),
    [
        ("LONG", [90, 95], [110, 120], -20, 20),
        ("SHORT", [110, 105], [90, 80], -20, 20),
    ],
)
def test_directional_profit_loss_and_rr(direction, stops, targets, expected_stop, expected_target):
    result = calculate_trade(trade(direction, stop_losses=stops, targets=targets))
    assert result["margin"] == 20
    assert result["risk"] == 20
    assert [scenario["net"] for scenario in result["scenarios"]] == [expected_stop, -10, expected_target, 40]
    assert result["scenarios"][2]["rr"] == 1
    assert result["scenarios"][3]["rr"] == 2
    assert result["scenarios"][0]["roi_pct_margin"] < 0
    assert result["scenarios"][2]["roi_pct_margin"] > 0


def test_fees_funding_and_fee_adjusted_break_even():
    result = calculate_trade(
        trade(
            direction="LONG",
            entry_price=100,
            quantity=1,
            commission_rate=1,
            funding_rate=2,
            funding_periods=1,
            stop_losses=[90],
            targets=[110],
        )
    )
    assert result["entry_fee"] == 1
    assert result["funding"] == 2
    assert result["scenarios"][0]["commission"] == pytest.approx(1.9)
    assert result["scenarios"][0]["net"] == pytest.approx(-13.9)
    assert result["break_even"] == pytest.approx(104.0404040404)


def test_negative_funding_is_a_rebate_and_short_break_even():
    result = calculate_trade(
        trade(
            direction="SHORT",
            entry_price=100,
            quantity=1,
            commission_rate=0,
            funding_rate=-1,
            funding_periods=2,
            stop_losses=[110],
            targets=[90],
        )
    )
    assert result["funding"] == -2
    assert result["scenarios"][1]["net"] == 12
    assert result["break_even"] == 102


def test_disabled_fees_funding_and_tiny_quantity():
    result = calculate_trade(
        trade(
            quantity=1e-12,
            commission_rate=10,
            funding_rate=10,
            include_entry_fee=False,
            include_exit_fee=False,
            include_funding=False,
            stop_losses=[90],
            targets=[110],
        )
    )
    assert result["entry_fee"] == 0
    assert result["funding"] == 0
    assert result["break_even"] == 100
    assert result["scenarios"][1]["net"] == pytest.approx(1e-11)


def test_very_high_leverage_and_negative_target_pnl():
    result = calculate_trade(trade(leverage=1000, targets=[80]))
    assert result["margin"] == pytest.approx(0.2)
    assert result["scenarios"][-1]["net"] < 0


def test_no_stops_has_no_risk_or_rr():
    result = calculate_trade(trade(stop_losses=[]))
    assert result["risk"] is None
    assert all(scenario["rr"] is None for scenario in result["scenarios"])


def test_full_exit_fee_has_no_finite_long_break_even():
    result = calculate_trade(trade(direction="LONG", commission_rate=100))
    assert result["break_even"] is None
