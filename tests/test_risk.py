import pytest

from backend.app.risk import position_size


def test_position_size_is_direction_independent_and_uses_absolute_distance():
    long_stop = position_size(entry=100, stop=90, risk_amount=10, leverage=10)
    short_stop = position_size(entry=100, stop=110, risk_amount=10, leverage=10)
    assert long_stop == short_stop
    assert long_stop.quantity == 1
    assert long_stop.notional == 100
    assert long_stop.margin == 10
    assert long_stop.stop_distance_pct == 10


@pytest.mark.parametrize(
    "args",
    [
        (0, 90, 10, 10),
        (100, 0, 10, 10),
        (100, 90, 0, 10),
        (100, 90, 10, 0),
        (100, 100, 10, 10),
    ],
)
def test_rejects_invalid_position_size_inputs(args):
    with pytest.raises(ValueError):
        position_size(*args)


def test_small_risk_and_high_leverage_are_supported():
    sized = position_size(entry=100, stop=99.999, risk_amount=0.0001, leverage=1000)
    assert sized.quantity == pytest.approx(0.1)
    assert sized.margin == pytest.approx(0.01)
