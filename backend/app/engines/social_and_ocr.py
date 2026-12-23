"""M07 Official Social & Ad Libraries, M08 Panel Notifications & M09 Bilingual OCR Parser."""

from datetime import date, datetime, timezone
import re
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.enums import (
    AdmiraltyCredibility,
    AdmiraltyReliability,
    ConfidenceLabel,
    InformationClass,
    SARStatus,
)
from app.core.sar_gate import SourceNotApprovedError
from app.engines.arabic_norm import normalize_bilingual
from app.engines.promo_classifier import classify_promotion
from app.engines.redaction import detect_and_redact_text
from app.models.expansion import SocialAdCreative
from app.models.governance import EvidenceRecord, SourceApprovalRecord
from app.models.panel import PanelMember, PanelSubmission

_PLATFORM_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("PLAT-BH-SWIFTBITE", ("swiftbite", "سويفت بايت")),
    ("PLAT-BH-DUNEDASH", ("dunedash", "ديون داش")),
    ("PLAT-BH-PEARLDROP", ("pearldrop", "بيرل دروب")),
    ("PLAT-BH-BAYEXPRESS", ("bayexpress", "باي اكسبرس", "باي إكسبرس")),
    ("PLAT-BH-CORALRUNNER", ("coralrunner", "كورال رنر")),
]

_LIBRARY_TO_SOURCE = {
    "OFFICIAL_ANNOUNCEMENT": "SRC-013",
    "SOCIAL_AD_ARCHIVE_A": "SRC-016",
    "SEARCH_AD_TRANSPARENCY": "SRC-017",
    "SHORT_VIDEO_AD_ARCHIVE": "SRC-018",
}

_AMOUNT_PATTERNS: dict[str, re.Pattern[str]] = {
    "subtotal_bhd": re.compile(
        r"(?:subtotal|item total|المجموع الفرعي)[:\s]*?(?:bhd|bd|د\.ب)?\s*(\d+(?:\.\d{1,3})?)",
        re.IGNORECASE,
    ),
    "delivery_fee_bhd": re.compile(
        r"(?:delivery fee|delivery|رسوم التوصيل|التوصيل)[:\s]*?(?:bhd|bd|د\.ب)?\s*(\d+(?:\.\d{1,3})?)",
        re.IGNORECASE,
    ),
    "service_fee_bhd": re.compile(
        r"(?:service fee|رسوم الخدمة)[:\s]*?(?:bhd|bd|د\.ب)?\s*(\d+(?:\.\d{1,3})?)",
        re.IGNORECASE,
    ),
    "discount_bhd": re.compile(
        r"(?:discount|promo|خصم)[:\s\-]*?(?:bhd|bd|د\.ب)?\s*(\d+(?:\.\d{1,3})?)",
        re.IGNORECASE,
    ),
    "total_payable_bhd": re.compile(
        r"(?:grand total|total payable|total|الإجمالي|الاجمالي|المبلغ الإجمالي)[:\s]*?(?:bhd|bd|د\.ب)?\s*(\d+(?:\.\d{1,3})?)",
        re.IGNORECASE,
    ),
}


def detect_platform_id(text: str) -> str | None:
    """Detect Bahrain delivery platform mention in English or Arabic copy."""
    norm = normalize_bilingual(text)
    raw_low = text.lower()
    for plt_id, kws in _PLATFORM_KEYWORDS:
        if any(k in norm or k in raw_low for k in kws):
            return plt_id
    return None


def extract_structured_ocr_fields(
    raw_text: str,
    ocr_engine_hint: str = "deterministic-bilingual-parser-v1",
) -> dict[str, Any]:
    """M09 Redaction-first bilingual receipt/notification parser built for M07 & M08.

    Strips Bahrain phones, emails, IBANs, cards, CPRs, and customer names/addresses
    before extracting platform, monetary fields (BHD), promo codes, and classification.
    """
    redacted_text, pii_tags = detect_and_redact_text(raw_text)
    detected_platform = detect_platform_id(redacted_text)
    promo_info = classify_promotion(redacted_text)

    extracted_amounts: dict[str, float | None] = {}
    for field_name, pattern in _AMOUNT_PATTERNS.items():
        m = pattern.search(redacted_text)
        extracted_amounts[field_name] = round(float(m.group(1)), 3) if m else None

    populated = sum(1 for v in extracted_amounts.values() if v is not None)
    confidence = min(0.95, 0.45 + 0.12 * populated + (0.15 if detected_platform else 0.0))

    return {
        "ocr_engine": ocr_engine_hint,
        "pii_redacted_before_parse": True,
        "pii_tags_stripped": pii_tags,
        "redacted_text": redacted_text,
        "detected_platform_id": detected_platform,
        "currency": "BHD",
        "amounts": extracted_amounts,
        "promotion_classification": promo_info,
        "extraction_confidence": round(confidence, 3),
    }


def ingest_official_ad_creative(
    db: Session,
    *,
    platform_id: str,
    source_library: str,
    advertiser_name: str,
    creative_text_en: str,
    creative_text_ar: str,
    started_at: date | None = None,
    ended_at: date | None = None,
    source_url: str = "https://ads-archive.demo.example/?country=BH",
) -> SocialAdCreative:
    """Ingest M07 public ad-library or announcement creative enforcing non-claim limits."""
    source_id = _LIBRARY_TO_SOURCE.get(source_library, "SRC-016")
    sar = db.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == source_id)
    ).scalar_one_or_none()
    if sar and sar.status in (SARStatus.SUSPENDED_OR_KILLED.value, SARStatus.RESTRICTED_SESSION_ONLY.value):
        raise SourceNotApprovedError(source_id=source_id, current_status=sar.status)

    combined = f"{creative_text_en} {creative_text_ar}".strip()
    promo = classify_promotion(combined or advertiser_name)
    now = datetime.now(timezone.utc)
    ev_id = f"EVID-AD-{now.strftime('%Y%m%d%H%M%S%f')[:18]}"

    ev = EvidenceRecord(
        evidence_id=ev_id,
        source_id=source_id,
        country_code="BH",
        source_url_or_ref=source_url,
        original_observation=f"[{source_library}] {advertiser_name}: {(creative_text_en or creative_text_ar)[:240]}",
        captured_at=now,
        collection_method="OFFICIAL_TRANSPARENCY_ARCHIVE",
        extracted_content_json={
            "source_library": source_library,
            "platform_id": platform_id,
            "promo": promo,
        },
        reliability=AdmiraltyReliability.A.value,
        credibility=AdmiraltyCredibility.TWO.value,
        admiralty_code="A2",
        confidence=ConfidenceLabel.HIGH.value,
        information_class=InformationClass.OBSERVED.value,
        verification_status="Observed",
        related_entity_ids_json=[platform_id],
    )
    db.add(ev)
    db.flush()

    ad = SocialAdCreative(
        country_code="BH",
        platform_id=platform_id,
        source_library=source_library,
        advertiser_name=advertiser_name,
        creative_text_en=creative_text_en,
        creative_text_ar=creative_text_ar,
        detected_promo_type=promo["promo_type"],
        detected_promo_code=promo["promo_code"],
        funding_source=promo["funding_source"],
        budget_disclosed=False,
        impressions_disclosed=False,
        targeting_disclosed=False,
        started_at=started_at,
        ended_at=ended_at,
        is_active=True,
        information_class=InformationClass.OBSERVED.value,
        evidence_id=ev_id,
    )
    db.add(ad)
    db.flush()
    return ad


def get_social_and_notifications_overview(db: Session) -> dict[str, Any]:
    """Return M07 Ad Archive creatives + M08 Panel-fed Notification Intelligence."""
    ads = db.execute(
        select(SocialAdCreative).order_by(desc(SocialAdCreative.created_at))
    ).scalars().all()
    short_video_sar = db.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == "SRC-018")
    ).scalar_one_or_none()

    notif_subs = db.execute(
        select(PanelSubmission)
        .where(PanelSubmission.submission_type.in_(["NOTIFICATION", "OFFER"]))
        .order_by(desc(PanelSubmission.created_at))
    ).scalars().all()
    active_panel_n = db.execute(
        select(func.count()).select_from(PanelMember).where(PanelMember.is_active.is_(True))
    ).scalar_one()

    return {
        "m07_policy": "Budgets, demographic targeting, and impression counts are NEVER estimated or claimed unless officially disclosed.",
        "short_video_archive_status": short_video_sar.status if short_video_sar else "SUSPENDED_OR_KILLED",
        "ads_count": len(ads),
        "ads": [
            {
                "ad_id": a.ad_id,
                "platform_id": a.platform_id,
                "source_library": a.source_library,
                "advertiser_name": a.advertiser_name,
                "creative_text_en": a.creative_text_en,
                "creative_text_ar": a.creative_text_ar,
                "detected_promo_type": a.detected_promo_type,
                "detected_promo_code": a.detected_promo_code,
                "funding_source": a.funding_source,
                "budget_disclosed": a.budget_disclosed,
                "impressions_disclosed": a.impressions_disclosed,
                "targeting_disclosed": a.targeting_disclosed,
                "started_at": a.started_at,
                "ended_at": a.ended_at,
                "information_class": a.information_class,
                "evidence_id": a.evidence_id,
            }
            for a in ads
        ],
        "m08_notifications": {
            "information_class": (
                InformationClass.PANEL_REPORTED.value if active_panel_n > 0 else InformationClass.UNAVAILABLE.value
            ),
            "panel_sample_n": active_panel_n,
            "notification_submissions_count": len(notif_subs),
            "note": (
                f"Panel-reported notification intelligence (n = {active_panel_n})"
                if active_panel_n > 0
                else "Unavailable: awaiting M20 Consented Panel notifications (never uses unconsented test accounts alone)."
            ),
            "items": [
                {
                    "submission_id": s.submission_id,
                    "platform_id": s.platform_id,
                    "customer_state": s.customer_state,
                    "probe_area_id": s.probe_area_id,
                    "extracted_fields": s.extracted_fields_json,
                    "evidence_id": s.evidence_id,
                }
                for s in notif_subs[:25]
            ],
        },
    }
