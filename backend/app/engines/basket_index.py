"""BHD Basket total calculation and strictly unpooled Relative Basket Index engine."""

from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Any

from app.core.enums import RunStatus

Q_BHD = Decimal("0.001")


def quantize_bhd(value: Decimal | float | int | str) -> Decimal:
    """Round monetary figure strictly to 3 decimal places (Bahraini fils)."""
    return Decimal(str(value)).quantize(Q_BHD, rounding=ROUND_HALF_UP)


def compute_basket_totals(
    item_subtotal: Decimal | float | str,
    item_discounts: Decimal | float | str,
    delivery_fee: Decimal | float | str,
    service_fee: Decimal | float | str = "0.000",
    small_order_fee: Decimal | float | str = "0.000",
    cashback_earned_bhd: Decimal | float | str = "0.000",
) -> dict[str, Decimal]:
    """Calculate total_payable and separate loyalty effective_net_payable (BayExpress Credit)."""
    sub = quantize_bhd(item_subtotal)
    disc = quantize_bhd(item_discounts)
    deliv = quantize_bhd(delivery_fee)
    svc = quantize_bhd(service_fee)
    small = quantize_bhd(small_order_fee)
    cashback = quantize_bhd(cashback_earned_bhd)

    discounted_sub = max(Decimal("0.000"), sub - abs(disc))
    total_payable = quantize_bhd(discounted_sub + deliv + svc + small)
    effective_net = quantize_bhd(max(Decimal("0.000"), total_payable - cashback))

    return {
        "total_payable": total_payable,
        "cashback_earned_bhd": cashback,
        "effective_net_payable": effective_net,
    }


def compute_relative_basket_index(
    observations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute Relative Index = Total_payable_{p,a,t,s} / median_q(Total_payable_{q,a,t,s}).

    CRITICAL GUARD: Never pools across customer_state, probe_id, slot_id, or basket_id.
    If caller passes mixed customer states, raises ValueError.
    """
    if not observations:
        return {"status": "Unavailable", "reason": "no_observations", "indices": []}

    distinct_states = {o.get("customer_state") for o in observations}
    if len(distinct_states) > 1:
        raise ValueError(
            f"Customer states cannot be pooled in Relative Basket Index calculation: {distinct_states}"
        )

    valid = [
        o for o in observations
        if o.get("is_available") is True
        and o.get("collection_status") in ("OBSERVED_OK", RunStatus.SUCCEEDED_WITH_CHANGES.value, RunStatus.SUCCEEDED_NO_CHANGE.value)
        and o.get("total_payable") is not None
    ]

    if len(valid) < 2:
        return {
            "status": "Unavailable",
            "reason": "fewer_than_two_available_platforms",
            "indices": [],
        }

    totals = [Decimal(str(o["total_payable"])) for o in valid]
    med = quantize_bhd(median(totals))
    if med <= Decimal("0.000"):
        return {"status": "Unavailable", "reason": "non_positive_median", "indices": []}

    results = []
    for o in valid:
        tot = quantize_bhd(o["total_payable"])
        rel = float((tot / med).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
        results.append({
            "platform_id": o["platform_id"],
            "total_payable_bhd": str(tot),
            "effective_net_payable_bhd": str(quantize_bhd(o.get("effective_net_payable", tot))),
            "median_payable_bhd": str(med),
            "relative_index": rel,
            "delta_pct": round((rel - 1.0) * 100, 1),
            "evidence_id": o.get("evidence_id"),
        })

    return {
        "status": "Available",
        "customer_state": next(iter(distinct_states)),
        "median_payable_bhd": str(med),
        "platforms_compared": len(valid),
        "indices": results,
    }
