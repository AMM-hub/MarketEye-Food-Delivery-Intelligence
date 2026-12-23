"""M07 Official Social & Ad Libraries, M08 Panel Notifications & M09 OCR Extractor endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.sar_gate import SourceNotApprovedError
from app.core.security import require_authenticated_claims
from app.engines.social_and_ocr import (
    extract_structured_ocr_fields,
    get_social_and_notifications_overview,
    ingest_official_ad_creative,
)
from app.engines.staged_agents import run_marketing_social_agent
from app.schemas.api import OcrExtractRequest, SocialAdCreateRequest

router = APIRouter(prefix="/social", tags=["M07/M08/M09 Social, Notifications & OCR"])


@router.get("/overview")
def get_social_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return M07 official ad creatives (with non-claim disclaimers) & M08 panel notifications."""
    return get_social_and_notifications_overview(db)


@router.post("/ads")
def add_official_ad_creative(
    body: SocialAdCreateRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Record an observed official ad-library creative while blocking suspended libraries (SRC-018)."""
    try:
        ad = ingest_official_ad_creative(
            db,
            platform_id=body.platform_id,
            source_library=body.source_library,
            advertiser_name=body.advertiser_name,
            creative_text_en=body.creative_text_en,
            creative_text_ar=body.creative_text_ar,
            started_at=body.started_at,
            ended_at=body.ended_at,
            source_url=body.source_url,
        )
        db.commit()
    except SourceNotApprovedError as exc:
        db.rollback()
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return {
        "ad_id": ad.ad_id,
        "platform_id": ad.platform_id,
        "source_library": ad.source_library,
        "detected_promo_type": ad.detected_promo_type,
        "detected_promo_code": ad.detected_promo_code,
        "funding_source": ad.funding_source,
        "budget_disclosed": ad.budget_disclosed,
        "impressions_disclosed": ad.impressions_disclosed,
        "targeting_disclosed": ad.targeting_disclosed,
        "evidence_id": ad.evidence_id,
    }


@router.post("/ocr/extract")
def run_bilingual_ocr_extract(
    body: OcrExtractRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Run M09 redaction-first bilingual receipt & offer parser built for M07/M08."""
    return extract_structured_ocr_fields(body.raw_text, ocr_engine_hint=body.ocr_engine_hint)


@router.post("/agent/run")
def invoke_marketing_social_agent(
    claims: dict[str, Any] = Depends(require_authenticated_claims),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run Stage 2 Marketing & Social Agent (read-only over M06/M07/M08)."""
    res = run_marketing_social_agent(db)
    db.commit()
    return res
