"""Promotions (KIQ-06) & In-Bahrain M20 Panel PII Redaction Preview endpoints."""

import base64
from typing import Any

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import InformationClass
from app.core.security import require_authenticated_claims
from app.engines.promo_classifier import classify_promotion
from app.engines.redaction import detect_and_redact_text, redact_panel_image_bytes
from app.models.governance import SourceApprovalRecord
from app.models.measurement import Promotion
from app.models.panel import PanelMember, PanelSubmission
from app.schemas.api import ClassifyPromoRequest, RedactTextRequest

router = APIRouter(prefix="/promotions", tags=["Promotions & M20 Panel (KIQ-06)"])


@router.get("")
def list_promotions_and_panel_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return tracked promotions (with funding undisclosed unless proven) + M20 panel status."""
    promos = db.execute(select(Promotion).order_by(desc(Promotion.created_at))).scalars().all()
    active_members = db.execute(
        select(func.count()).select_from(PanelMember).where(PanelMember.is_active.is_(True))
    ).scalar_one()
    panel_subs = db.execute(select(func.count()).select_from(PanelSubmission)).scalar_one()
    sar_panel = db.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == "SRC-020")
    ).scalar_one_or_none()

    return {
        "promotions": [
            {
                "promo_id": p.promo_id,
                "platform_id": p.platform_id,
                "title_en": p.title_en,
                "title_ar": p.title_ar,
                "promo_type": p.promo_type,
                "discount_value_text": p.discount_value_text,
                "promo_code": p.promo_code,
                "funding_source": p.funding_source,
                "start_date": p.start_date,
                "end_date": p.end_date,
                "information_class": p.information_class,
                "evidence_id": p.evidence_id,
            }
            for p in promos
        ],
        "panel_summary": {
            "sar_status": sar_panel.status if sar_panel else "MISSING",
            "active_panel_n": active_members,
            "submissions_count": panel_subs,
            "information_class": (
                InformationClass.PANEL_REPORTED.value if active_members > 0 else InformationClass.UNAVAILABLE.value
            ),
            "note": (
                "M20 Consumer Panel onboarding gated on DPIA, bilingual consent & agency contract (SAR-020). In-Bahrain redaction sandbox active for validation."
                if active_members == 0 else f"Panel-reported (n = {active_members})"
            ),
        },
    }


@router.post("/classify")
def classify_promo_text(
    body: ClassifyPromoRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Run bilingual Gulf Arabic & English promo classifier on candidate copy."""
    return classify_promotion(body.text)


@router.post("/panel/redact-text")
def redact_text_preview(
    body: RedactTextRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Demonstrate PDPL Bahrain PII redaction (phones, CPR, IBAN, cards, names/addresses)."""
    redacted, tags = detect_and_redact_text(body.raw_text)
    return {
        "redacted_text": redacted,
        "pii_tags_detected": tags,
        "aws_region_enforced": "me-south-1",
    }


@router.post("/panel/redact-image")
async def redact_image_preview(
    file: UploadFile = File(...),
    ocr_text_hint: str = Form(default=""),
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Run sovereign in-Bahrain image EXIF strip + PII blackout mask preview (not persisted)."""
    raw_bytes = await file.read()
    res = redact_panel_image_bytes(raw_bytes, ocr_text_hint=ocr_text_hint)
    encoded_png = base64.b64encode(res["redacted_png_bytes"]).decode("ascii")
    return {
        "image_sha256": res["image_sha256"],
        "image_dhash": res["image_dhash"],
        "exif_stripped": res["exif_stripped"],
        "boxes_masked": res["boxes_masked"],
        "pii_tags_detected": res["pii_tags_detected"],
        "redacted_text": res["redacted_text"],
        "redacted_png_base64": encoded_png,
        "retention_rule": "Raw uploads deleted <= 30 days inside AWS me-south-1",
    }
