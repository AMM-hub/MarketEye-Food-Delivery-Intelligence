"""M10 Cross-Source Correlation Engine (strictly Hypothesis, never states causation)."""

from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import InformationClass
from app.models.measurement import Promotion
from app.models.platforms import MerchantProgram, PlatformRegistryEvent


def correlate_cross_source_events(
    db: Session,
    window_days: int = 7,
) -> dict[str, Any]:
    """Identify temporal & platform co-occurrences across MerchantPrograms, Promotions, and Registry Events."""
    programs = db.execute(select(MerchantProgram)).scalars().all()
    promos = db.execute(select(Promotion)).scalars().all()
    reg_events = db.execute(select(PlatformRegistryEvent)).scalars().all()

    candidates: list[dict[str, Any]] = []
    win = timedelta(days=window_days)

    # Link promotions and merchant programs sharing a platform within temporal window
    for pr in promos:
        for mp in programs:
            if pr.platform_id != mp.platform_id:
                continue
            if pr.start_date and mp.start_date and abs(pr.start_date - mp.start_date) <= win:
                candidates.append({
                    "correlation_id": f"CORR-{pr.promo_id}-{mp.program_id}",
                    "platform_id": pr.platform_id,
                    "information_class": InformationClass.HYPOTHESIS.value,
                    "summary_en": f"Co-occurring launch window on {pr.platform_id}: promotion '{pr.title_en}' and merchant program '{mp.title_en}' appeared within {abs((pr.start_date - mp.start_date).days)} day(s).",
                    "summary_ar": f"تزامن زمني على {pr.platform_id}: ظهر العرض الترويجي '{pr.title_ar}' بالتوازي مع برنامج التاجر '{mp.title_ar}'.",
                    "temporal_gap_days": abs((pr.start_date - mp.start_date).days),
                    "supporting_evidence_ids": sorted({pr.evidence_id, mp.evidence_id}),
                    "alternative_explanations": "Independent seasonal marketing and merchant-onboarding calendars scheduled concurrently.",
                })

    # Link platform registry milestones with contemporaneous merchant programs
    for re_ev in reg_events:
        re_date = re_ev.event_date.date()
        for mp in programs:
            if re_ev.platform_id != mp.platform_id or not mp.start_date:
                continue
            if abs(re_date - mp.start_date) <= win:
                candidates.append({
                    "correlation_id": f"CORR-{re_ev.event_id}-{mp.program_id}",
                    "platform_id": re_ev.platform_id,
                    "information_class": InformationClass.HYPOTHESIS.value,
                    "summary_en": f"Market entry correlation on {re_ev.platform_id}: registry milestone ({re_ev.new_status}) aligns within {abs((re_date - mp.start_date).days)} day(s) of '{mp.title_en}'.",
                    "summary_ar": f"ارتباط إطلاق السوق على {re_ev.platform_id}: تزامن التحول إلى {re_ev.new_status} مع إطلاق '{mp.title_ar}'.",
                    "temporal_gap_days": abs((re_date - mp.start_date).days),
                    "supporting_evidence_ids": sorted({re_ev.evidence_id, mp.evidence_id}),
                    "alternative_explanations": "Pre-launch vendor recruitment waves often precede or run independently of consumer app campaigns.",
                })

    return {
        "disclaimer": "Cross-source correlation does not establish causation; all outputs carry Hypothesis class.",
        "window_days": window_days,
        "count": len(candidates),
        "candidates": candidates,
    }
