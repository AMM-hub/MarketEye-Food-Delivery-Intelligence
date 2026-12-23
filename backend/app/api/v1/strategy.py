"""Platform Strategy (M19): Registry, Subscriptions, Merchant Programs, Disclosures & Regulatory Watch."""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.platforms import (
    CorporateDisclosure,
    MerchantProgram,
    Platform,
    PlatformRegistryEvent,
    RegulatoryEvent,
    SubscriptionPlan,
)

router = APIRouter(prefix="/strategy", tags=["Platform Strategy M19 (KIQ-02/05/09)"])


@router.get("/overview")
def get_m19_strategy(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return complete M19 dataset preserving corporate group links and geographic scope tags."""
    platforms = db.execute(select(Platform).order_by(Platform.platform_id)).scalars().all()
    events = db.execute(
        select(PlatformRegistryEvent).order_by(desc(PlatformRegistryEvent.event_date))
    ).scalars().all()
    subs = db.execute(select(SubscriptionPlan)).scalars().all()
    programs = db.execute(select(MerchantProgram)).scalars().all()
    disclosures = db.execute(select(CorporateDisclosure)).scalars().all()
    reg_events = db.execute(
        select(RegulatoryEvent).order_by(desc(RegulatoryEvent.published_date))
    ).scalars().all()

    return {
        "platforms": [
            {
                "platform_id": p.platform_id,
                "name": p.name,
                "name_ar": p.name_ar,
                "parent_company": p.parent_company,
                "parent_group_id": p.parent_group_id,
                "listing_status": p.listing_status,
                "verticals": p.verticals_json,
                "status": p.status,
                "in_mvp_probes": p.in_mvp_probes,
                "verification_status": p.verification_status,
                "notes": p.notes,
                "first_evidence_at": p.first_evidence_at,
                "last_evidence_at": p.last_evidence_at,
            }
            for p in platforms
        ],
        "registry_events": [
            {
                "event_id": e.event_id,
                "platform_id": e.platform_id,
                "previous_status": e.previous_status,
                "new_status": e.new_status,
                "summary_en": e.summary_en,
                "summary_ar": e.summary_ar,
                "evidence_id": e.evidence_id,
                "event_date": e.event_date,
            }
            for e in events
        ],
        "subscriptions": [
            {
                "plan_id": s.plan_id,
                "platform_id": s.platform_id,
                "plan_name": s.plan_name,
                "monthly_price_bhd": str(s.monthly_price_bhd) if s.monthly_price_bhd is not None else "Unavailable",
                "benefits_summary": s.benefits_summary,
                "eligibility_notes": s.eligibility_notes,
                "trial_offer": s.trial_offer,
                "information_class": s.information_class,
                "evidence_id": s.evidence_id,
            }
            for s in subs
        ],
        "merchant_programs": [
            {
                "program_id": m.program_id,
                "platform_id": m.platform_id,
                "category": m.category,
                "title_en": m.title_en,
                "title_ar": m.title_ar,
                "terms_summary": m.terms_summary,
                "eligibility": m.eligibility,
                "start_date": m.start_date,
                "end_date": m.end_date,
                "information_class": m.information_class,
                "evidence_id": m.evidence_id,
            }
            for m in programs
        ],
        "corporate_disclosures": [
            {
                "disclosure_id": d.disclosure_id,
                "platform_id": d.platform_id,
                "exchange": d.exchange,
                "period_label": d.period_label,
                "scope_level": d.scope_level,
                "bahrain_broken_out": d.bahrain_broken_out,
                "metric_name": d.metric_name,
                "metric_value": d.metric_value,
                "scope_caveat": d.scope_caveat,
                "evidence_id": d.evidence_id,
            }
            for d in disclosures
        ],
        "regulatory_events": [
            {
                "reg_id": r.reg_id,
                "country_code": r.country_code,
                "authority": r.authority,
                "instrument_ref": r.instrument_ref,
                "status": r.status,
                "summary_en": r.summary_en,
                "summary_ar": r.summary_ar,
                "published_date": r.published_date,
                "evidence_id": r.evidence_id,
            }
            for r in reg_events
        ],
    }
