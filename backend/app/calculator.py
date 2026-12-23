from dataclasses import asdict, dataclass


@dataclass
class Scenario:
    label: str
    exit: float
    gross: float
    commission: float
    funding: float
    net: float
    pnl_pct_notional: float
    roi_pct_margin: float
    rr: float | None


def calculate_trade(t):
    notional = t.entry_price * t.quantity
    margin = notional / t.leverage
    entry_fee = notional * t.commission_rate / 100 if t.include_entry_fee else 0
    funding = notional * t.funding_rate / 100 * t.funding_periods if t.include_funding else 0

    def scenario(exit_price, label):
        gross = (
            (exit_price - t.entry_price) if t.direction == "LONG" else (t.entry_price - exit_price)
        ) * t.quantity
        exit_fee = exit_price * t.quantity * t.commission_rate / 100 if t.include_exit_fee else 0
        net = gross - entry_fee - exit_fee - funding
        pnl_pct = (net / notional * 100) if notional else 0
        roi = (net / margin * 100) if margin else 0
        return gross, exit_fee, net, pnl_pct, roi

    scenarios = []
    stop_results = []
    for i, stop in enumerate(t.stop_losses, 1):
        gross, exit_fee, net, pnl_pct, roi = scenario(stop, f"SL {i}")
        stop_results.append(net)
        scenarios.append(
            Scenario(f"SL {i}", stop, gross, entry_fee + exit_fee, funding, net, pnl_pct, roi, None)
        )
    risk = max((max(0, -net) for net in stop_results), default=None)

    for i, target in enumerate(t.targets, 1):
        gross, exit_fee, net, pnl_pct, roi = scenario(target, f"Target {i}")
        rr = (net / risk) if risk and risk > 0 else None
        scenarios.append(
            Scenario(f"Target {i}", target, gross, entry_fee + exit_fee, funding, net, pnl_pct, roi, rr)
        )

    # This estimate omits maintenance margin, risk tiers and exchange-specific buffers.
    entry_fee_rate = t.commission_rate / 100 if t.include_entry_fee else 0
    exit_fee_rate = t.commission_rate / 100 if t.include_exit_fee else 0
    if t.direction == "LONG":
        liq = t.entry_price * (1 - 1 / t.leverage)
        break_even = (
            (t.entry_price * (1 + entry_fee_rate) + funding / t.quantity) / (1 - exit_fee_rate)
            if exit_fee_rate < 1
            else None
        )
    else:
        liq = t.entry_price * (1 + 1 / t.leverage)
        break_even = (t.entry_price * (1 - entry_fee_rate) - funding / t.quantity) / (1 + exit_fee_rate)

    return {
        "notional": notional,
        "margin": margin,
        "entry_fee": entry_fee,
        "funding": funding,
        "risk": risk,
        "risk_pct_margin": (risk / margin * 100) if risk is not None and margin else None,
        "break_even": break_even,
        "liquidation_estimate": liq,
        "scenarios": [asdict(s) for s in scenarios],
    }
