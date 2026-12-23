from dataclasses import dataclass


@dataclass
class PositionSizing:
    quantity: float
    notional: float
    margin: float
    risk_amount: float
    stop_distance_pct: float


def position_size(entry: float, stop: float, risk_amount: float, leverage: float) -> PositionSizing:
    if entry <= 0 or stop <= 0 or risk_amount <= 0 or leverage <= 0:
        raise ValueError("entry, stop, risk_amount and leverage must be positive")
    distance = abs(entry - stop)
    if distance == 0:
        raise ValueError("entry and stop must differ")
    quantity = risk_amount / distance
    notional = quantity * entry
    margin = notional / leverage
    return PositionSizing(quantity, notional, margin, risk_amount, distance / entry * 100)
