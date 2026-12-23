"""Point-in-Time Historical Market Reconstruction Engine (`reconstruct_market_as_of`)."""

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import InformationClass
from app.models.governance import DetectedChange, EvidenceRecord, HistoricalSnapshot
from app.models.measurement import BasketObservation, Promotion
from app.models.platforms import MerchantProgram, Platform, PlatformRegistryEvent
from app.models.restaurants import RestaurantBranch, RestaurantBrand


def reconstruct_market_as_of(db: Session, as_of: date) -> dict[str, Any]:
    """Reconstruct Bahrain delivery market state at any historical date without look-ahead leakage."""
    cutoff_dt = datetime(as_of.year, as_of.month, as_of.day, 23, 59, 59, tzinfo=timezone.utc)

    platforms = db.execute(select(Platform)).scalars().all()
    reg_events = db.execute(
        select(PlatformRegistryEvent)
        .where(PlatformRegistryEvent.event_date <= cutoff_dt)
        .order_by(PlatformRegistryEvent.event_date)
    ).scalars().all()

    status_by_plt: dict[str, dict[str, Any]] = {}
    for p in platforms:
        first_dt = p.first_evidence_at if p.first_evidence_at.tzinfo else p.first_evidence_at.replace(tzinfo=timezone.utc)
        if first_dt <= cutoff_dt:
            status_by_plt[p.platform_id] = {
                "platform_id": p.platform_id,
                "name": p.name,
                "status_on_date": p.status,
                "parent_group_id": p.parent_group_id,
                "events_applied": 0,
            }

    for ev in reg_events:
        if ev.platform_id in status_by_plt:
            status_by_plt[ev.platform_id]["status_on_date"] = ev.new_status
            status_by_plt[ev.platform_id]["events_applied"] += 1

    brands_count = db.execute(
        select(func.count()).select_from(RestaurantBrand).where(RestaurantBrand.created_at <= cutoff_dt)
    ).scalar_one()
    branches_count = db.execute(
        select(func.count()).select_from(RestaurantBranch).where(RestaurantBranch.created_at <= cutoff_dt)
    ).scalar_one()

    active_promos = [
        {
            "promo_id": pr.promo_id,
            "platform_id": pr.platform_id,
            "title_en": pr.title_en,
            "promo_type": pr.promo_type,
            "evidence_id": pr.evidence_id,
        }
        for pr in db.execute(select(Promotion).where(Promotion.created_at <= cutoff_dt)).scalars().all()
        if (pr.start_date is None or pr.start_date <= as_of) and (pr.end_date is None or pr.end_date >= as_of)
    ]

    active_programs = [
        {
            "program_id": mp.program_id,
            "platform_id": mp.platform_id,
            "title_en": mp.title_en,
            "evidence_id": mp.evidence_id,
        }
        for mp in db.execute(select(MerchantProgram).where(MerchantProgram.created_at <= cutoff_dt)).scalars().all()
        if (mp.start_date is None or mp.start_date <= as_of) and (mp.end_date is None or mp.end_date >= as_of)
    ]

    obs_count = db.execute(
        select(func.count())
        .select_from(BasketObservation)
        .where(BasketObservation.observed_at <= cutoff_dt, BasketObservation.is_sandbox.is_(False))
    ).scalar_one()
    changes_count = db.execute(
        select(func.count()).select_from(DetectedChange).where(DetectedChange.detected_at <= cutoff_dt)
    ).scalar_one()
    snapshots_count = db.execute(
        select(func.count()).select_from(HistoricalSnapshot).where(HistoricalSnapshot.captured_at <= cutoff_dt)
    ).scalar_one()
    evidence_count = db.execute(
        select(func.count()).select_from(EvidenceRecord).where(EvidenceRecord.captured_at <= cutoff_dt)
    ).scalar_one()

    return {
        "as_of": as_of.isoformat(),
        "cutoff_utc": cutoff_dt.isoformat(),
        "information_class": InformationClass.VERIFIED.value,
        "platforms_active_state": list(status_by_plt.values()),
        "counts_as_of": {
            "brands": brands_count,
            "branches": branches_count,
            "active_promotions": len(active_promos),
            "active_merchant_programs": len(active_programs),
            "basket_observations": obs_count,
            "detected_changes": changes_count,
            "historical_snapshots": snapshots_count,
            "evidence_records": evidence_count,
        },
        "active_promotions": active_promos,
        "active_merchant_programs": active_programs,
    }
