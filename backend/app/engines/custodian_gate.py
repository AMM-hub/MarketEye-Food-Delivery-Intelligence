"""Independent Merchant Custodian Enclave enforcing Bahrain Competition Law No. 31/2018."""

from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.custodian import (
    CustodianAccessLog,
    CustodianMerchant,
    CustodianRawOrder,
    MerchantAggregate,
)

# TODO(counsel): Confirm Bahrain Competition Law No. 31/2018 legal basis and exact
# numeric thresholds for minimum contributor groups, dominance ceiling, historical lag,
# repeated-query throttling, overlapping-period differencing, and complementary cell suppression.
MIN_CONTRIBUTOR_GROUPS = 5
MIN_DISTRIBUTION_GROUPS = 10  # TODO(counsel): Confirm 10-group threshold for releasing distribution bands & payout %
MAX_SINGLE_GROUP_DOMINANCE = 0.35
MIN_HISTORICAL_LAG_DAYS = 30
# TODO(counsel): Confirm coarse volume band edges prevent merchant re-identification in small sub-categories.
VOLUME_BANDS: list[tuple[int, int | None, str]] = [
    (0, 99, "<100"),
    (100, 249, "100-249"),
    (250, 499, "250-499"),
    (500, 999, "500-999"),
    (1000, 2499, "1,000-2,499"),
    (2500, None, "2,500+"),
]


def to_volume_band(value: float | int) -> str:
    """Map a numeric weekly order count into an approved coarse disclosure band."""
    rounded = int(round(value))
    if rounded < 0:
        raise ValueError(f"Volume must be non-negative, got {value}")
    for low, high, label in VOLUME_BANDS:
        if high is None:
            if rounded >= low:
                return label
        elif low <= rounded <= high:
            return label
    return VOLUME_BANDS[-1][2]


def serialize_merchant_aggregate(agg: MerchantAggregate) -> dict[str, Any]:
    """Serialize a released MerchantAggregate without ever exposing legacy exact numeric fields."""
    dist_ok = (
        agg.contributor_group_count >= MIN_DISTRIBUTION_GROUPS
        and bool(agg.distribution_released)
    )
    return {
        "aggregate_id": agg.aggregate_id,
        "category": agg.category,
        "period_start": agg.period_start,
        "period_end": agg.period_end,
        "contributor_group_count": agg.contributor_group_count,
        "distribution_released": dist_ok,
        "p25_weekly_orders_band": agg.p25_weekly_orders_band if dist_ok else None,
        "median_weekly_orders_band": agg.median_weekly_orders_band if dist_ok else None,
        "p75_weekly_orders_band": agg.p75_weekly_orders_band if dist_ok else None,
        "avg_net_payout_pct_rounded": agg.avg_net_payout_pct_rounded if dist_ok else None,
        "suppression_note": agg.suppression_note,
    }

_FORBIDDEN_PII_KEYS = frozenset({
    "customer_name", "customer_phone", "phone", "address", "delivery_address", "email", "card_number"
})


class CustodianComplianceError(ValueError):
    """Raised when a merchant payload violates Law 31/2018 future-data or boundary rules."""


def ingest_merchant_order_record(
    custodian_db: Session,
    payload: dict[str, Any],
    as_of_date: date | None = None,
) -> CustodianRawOrder:
    """Validate and ingest historical merchant sales while stripping any consumer PII."""
    today = as_of_date or date.today()
    period_end = payload["period_end"]
    if isinstance(period_end, str):
        period_end = date.fromisoformat(period_end)
    period_start = payload["period_start"]
    if isinstance(period_start, str):
        period_start = date.fromisoformat(period_start)

    if period_end > today:
        raise CustodianComplianceError(
            "Future-dated merchant sales, prices, or plans are strictly prohibited under Law No. 31/2018."
        )

    # Boundary PII sanitization: strip forbidden consumer keys in memory
    sanitized = {k: v for k, v in payload.items() if k.lower() not in _FORBIDDEN_PII_KEYS}

    merchant = custodian_db.execute(
        select(CustodianMerchant).where(CustodianMerchant.merchant_id == sanitized["merchant_id"])
    ).scalar_one()

    row = CustodianRawOrder(
        merchant_id=merchant.merchant_id,
        parent_cr_group_id=merchant.parent_cr_group_id,
        category=merchant.category,
        platform_id=sanitized["platform_id"],
        period_start=period_start,
        period_end=period_end,
        weekly_orders=int(sanitized["weekly_orders"]),
        gross_sales_bhd=Decimal(str(sanitized["gross_sales_bhd"])),
        net_payout_bhd=Decimal(str(sanitized["net_payout_bhd"])),
    )
    custodian_db.add(row)
    custodian_db.flush()
    return row


def _check_existing_or_overlap(
    existing_rows: list[MerchantAggregate],
    p_start: date,
    p_end: date,
    distinct_groups: int,
) -> str | None:
    """Detect duplicate releases, cohort churn on an existing cell, or overlapping periods.

    Returns:
      - "SKIP_DUPLICATE" when the exact cell with the same contributor count was already released
      - "OVERLAPPING_OR_DIFFERENCING_RISK" when cohort churn or period overlap creates differencing risk
      - None when safe to proceed
    """
    # TODO(counsel): Confirm repeated-query and complementary-cell differencing rules across
    # governorates/categories in addition to same-category temporal overlaps and cohort churn.
    for ex in existing_rows:
        if ex.period_start == p_start and ex.period_end == p_end:
            if ex.contributor_group_count != distinct_groups:
                return "OVERLAPPING_OR_DIFFERENCING_RISK"
            return "SKIP_DUPLICATE"
        if ex.period_start <= p_end and p_start <= ex.period_end:
            return "OVERLAPPING_OR_DIFFERENCING_RISK"
    return None


def _suppression_entry(category: str, p_start: date, p_end: date, reason: str) -> dict[str, Any]:
    return {
        "category": category,
        "period_start": p_start.isoformat(),
        "period_end": p_end.isoformat(),
        "reason": reason,
    }


def export_safe_aggregates(
    custodian_db: Session,
    main_db: Session,
    actor_id: str,
    as_of_date: date | None = None,
) -> dict[str, Any]:
    """Compute anonymized merchant benchmarks suppressing any cell failing Law 31/2018 rules.

    Mandatory Safeguards:
      1. >= 5 distinct parent CR groups (`parent_cr_group_id`) per cell
      2. Single-group dominance <= 35% of cell weekly order volume
      3. period_end <= as_of_date - 30 days (historical lag >= 1 month)
      4. >= 10 distinct CR groups before releasing coarse volume bands & rounded payout %
      5. Overlapping-period and same-cell cohort-churn differencing guards
    """
    ref_date = as_of_date or date.today()
    lag_cutoff = ref_date - timedelta(days=MIN_HISTORICAL_LAG_DAYS)

    rows = custodian_db.execute(select(CustodianRawOrder)).scalars().all()

    # Group by (category, period_start, period_end)
    cells: dict[tuple[str, date, date], list[CustodianRawOrder]] = {}
    for r in rows:
        cells.setdefault((r.category, r.period_start, r.period_end), []).append(r)

    existing_by_cat: dict[str, list[MerchantAggregate]] = {}
    for ex in main_db.execute(select(MerchantAggregate)).scalars().all():
        existing_by_cat.setdefault(ex.category, []).append(ex)

    released: list[MerchantAggregate] = []
    suppressed_reasons: list[dict[str, Any]] = []

    for (category, p_start, p_end), cell_rows in sorted(cells.items()):
        if p_end > lag_cutoff:
            suppressed_reasons.append(_suppression_entry(category, p_start, p_end, "INSUFFICIENT_HISTORICAL_LAG"))
            continue

        # Deduplicate multi-brand groups by parent_cr_group_id!
        orders_by_group: dict[str, int] = {}
        payout_ratios: list[float] = []
        for r in cell_rows:
            orders_by_group[r.parent_cr_group_id] = orders_by_group.get(r.parent_cr_group_id, 0) + r.weekly_orders
            if r.gross_sales_bhd > 0:
                payout_ratios.append(float(r.net_payout_bhd / r.gross_sales_bhd))

        distinct_groups = len(orders_by_group)
        total_orders = sum(orders_by_group.values())
        max_share = (max(orders_by_group.values()) / total_orders) if total_orders > 0 else 1.0

        overlap_status = _check_existing_or_overlap(
            existing_by_cat.get(category, []), p_start, p_end, distinct_groups
        )
        if overlap_status == "SKIP_DUPLICATE":
            continue
        if overlap_status == "OVERLAPPING_OR_DIFFERENCING_RISK":
            suppressed_reasons.append(_suppression_entry(category, p_start, p_end, overlap_status))
            continue

        if distinct_groups < MIN_CONTRIBUTOR_GROUPS:
            suppressed_reasons.append(_suppression_entry(category, p_start, p_end, "BELOW_MIN_CONTRIBUTOR_GROUPS"))
            continue

        if max_share > MAX_SINGLE_GROUP_DOMINANCE:
            suppressed_reasons.append(_suppression_entry(category, p_start, p_end, "DOMINANCE_THRESHOLD_EXCEEDED"))
            continue

        group_vols = sorted(orders_by_group.values())
        n = len(group_vols)
        if distinct_groups >= MIN_DISTRIBUTION_GROUPS:
            distribution_released = True
            p25_band: str | None = to_volume_band(group_vols[max(0, n // 4)])
            median_band: str | None = to_volume_band(median(group_vols))
            p75_band: str | None = to_volume_band(group_vols[min(n - 1, (3 * n) // 4)])
            avg_ratio = (sum(payout_ratios) / len(payout_ratios)) if payout_ratios else 0.0
            avg_payout_pct: int | None = int(round(avg_ratio * 100))
            suppression_note: str | None = None
        else:
            distribution_released = False
            p25_band = None
            median_band = None
            p75_band = None
            avg_payout_pct = None
            suppression_note = "Distribution bands and payout ratio suppressed below 10-group threshold (TODO(counsel))"

        agg = MerchantAggregate(
            category=category,
            period_start=p_start,
            period_end=p_end,
            contributor_group_count=distinct_groups,
            max_contributor_share=round(max_share, 4),
            median_weekly_orders=None,
            p25_weekly_orders=None,
            p75_weekly_orders=None,
            avg_net_payout_ratio=None,
            distribution_released=distribution_released,
            median_weekly_orders_band=median_band,
            p25_weekly_orders_band=p25_band,
            p75_weekly_orders_band=p75_band,
            avg_net_payout_pct_rounded=avg_payout_pct,
            suppression_note=suppression_note,
        )
        main_db.add(agg)
        released.append(agg)
        existing_by_cat.setdefault(category, []).append(agg)

    custodian_db.add(CustodianAccessLog(
        actor_id=actor_id,
        purpose="LAW_31_2018_SAFE_AGGREGATION_EXPORT",
        cells_evaluated=len(cells),
        cells_suppressed=len(suppressed_reasons),
    ))
    custodian_db.flush()
    main_db.flush()

    return {
        "cells_evaluated": len(cells),
        "cells_released": len(released),
        "cells_suppressed": len(suppressed_reasons),
        "suppressed_reasons": suppressed_reasons,
        "released_items": [serialize_merchant_aggregate(agg) for agg in released],
    }
