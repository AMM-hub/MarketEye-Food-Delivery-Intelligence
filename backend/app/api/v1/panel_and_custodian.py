"""M20 Consented Panel PDPL Portability/Erasure & Law 31/2018 Custodian Enclave endpoints."""

from datetime import datetime, timezone
import hashlib
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_custodian_db, get_db
from app.core.enums import (
    AdmiraltyCredibility,
    AdmiraltyReliability,
    ConfidenceLabel,
    InformationClass,
    UserRole,
)
from app.core.sar_gate import SourceNotApprovedError, enforce_sar_approved
from app.core.security import require_authenticated_claims, write_audit_log
from app.engines.custodian_gate import export_safe_aggregates, ingest_merchant_order_record
from app.engines.social_and_ocr import extract_structured_ocr_fields
from app.models.custodian import CustodianMerchant
from app.models.governance import EvidenceRecord
from app.models.panel import PanelConsent, PanelMember, PanelSubmission
from app.schemas.api import (
    CustodianMerchantCreateRequest,
    CustodianOrderCreateRequest,
    PanelMemberCreateRequest,
    PanelSubmissionCreateRequest,
)

router = APIRouter(tags=["M20 Panel PDPL & Independent Merchant Custodian"])


def _require_custodian_role(claims: dict[str, Any] = Depends(require_authenticated_claims)) -> dict[str, Any]:
    if claims.get("role") not in (UserRole.CUSTODIAN_OPERATOR.value, UserRole.ADMIN.value):
        raise HTTPException(
            status_code=403,
            detail="Law No. 31/2018 Enclave Boundary: Custodian_Operator or Admin role required.",
        )
    return claims


@router.post("/panel/members")
def register_panel_member(body: PanelMemberCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Register pseudonymous M20 panelist with explicit revocable Bahrain PDPL consent."""
    member = PanelMember(
        governorate=body.governorate,
        probe_area_id=body.probe_area_id,
        primary_platform_id=body.primary_platform_id,
        is_subscriber=body.is_subscriber,
        preferred_language=body.preferred_language,
        reliability_score=1.0,
        is_active=True,
    )
    db.add(member)
    db.flush()

    consent = PanelConsent(
        member_uuid=member.member_uuid,
        consent_version=body.consent_version,
        language=body.preferred_language,
    )
    db.add(consent)
    write_audit_log(
        db=db,
        actor_id=member.member_uuid,
        action="PANEL_CONSENT_ACCEPTED",
        entity_type="PanelMember",
        entity_id=member.member_uuid,
        payload={"consent_version": body.consent_version},
    )
    db.commit()
    return {
        "member_uuid": member.member_uuid,
        "consent_id": consent.consent_id,
        "governorate": member.governorate,
        "primary_platform_id": member.primary_platform_id,
        "is_active": member.is_active,
    }


@router.post("/panel/submissions")
def submit_panel_artifact(body: PanelSubmissionCreateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Ingest M20 panel receipt/notification after PDPL consent, duplicate check & pre-storage redaction."""
    settings = get_settings()
    if body.is_sandbox:
        if not settings.allow_sandbox_test_observations and settings.app_env == "production":
            raise HTTPException(status_code=403, detail="Sandbox panel submissions disabled in production.")
    else:
        try:
            enforce_sar_approved(db, "SRC-020")
        except SourceNotApprovedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    member = db.execute(
        select(PanelMember).where(PanelMember.member_uuid == body.member_uuid)
    ).scalar_one_or_none()
    if member is None or not member.is_active:
        raise HTTPException(status_code=404, detail="Active consenting panel member not found.")

    active_consent = db.execute(
        select(PanelConsent).where(
            PanelConsent.member_uuid == body.member_uuid,
            PanelConsent.revoked_at.is_(None),
        )
    ).scalar_one_or_none()
    if active_consent is None:
        raise HTTPException(status_code=403, detail="PDPL consent revoked or missing; submission blocked.")

    # Redact PII BEFORE parsing or persisting anything
    parsed = extract_structured_ocr_fields(body.ocr_raw_text)
    payload_sha256 = hashlib.sha256(parsed["redacted_text"].encode("utf-8")).hexdigest()
    dup = db.execute(
        select(PanelSubmission).where(PanelSubmission.image_sha256 == payload_sha256)
    ).scalar_one_or_none()
    if dup is not None:
        raise HTTPException(status_code=409, detail="Duplicate panel submission detected via SHA-256 hash.")

    now = datetime.now(timezone.utc)
    ev_id = f"EVID-PNL-{now.strftime('%Y%m%d%H%M%S%f')[:18]}"
    db.add(EvidenceRecord(
        evidence_id=ev_id,
        source_id="SRC-020",
        country_code="BH",
        source_url_or_ref=f"panel://{member.member_uuid}",
        original_observation=f"[REDACTED PANEL {body.submission_type}] {parsed['redacted_text'][:220]}",
        captured_at=now,
        collection_method="PANEL_SANDBOX_REDACTED" if body.is_sandbox else "CONSENTED_PANEL_REDACTED",
        extracted_content_json=parsed,
        reliability=AdmiraltyReliability.C.value,
        credibility=AdmiraltyCredibility.TWO.value,
        admiralty_code="C2",
        confidence=ConfidenceLabel.LOW.value,
        information_class=InformationClass.PANEL_REPORTED.value,
        verification_status="Panel-reported",
        related_entity_ids_json=[body.platform_id],
    ))
    db.flush()

    sub = PanelSubmission(
        member_uuid=member.member_uuid,
        platform_id=body.platform_id,
        submission_type=body.submission_type,
        customer_state=body.customer_state,
        probe_area_id=body.probe_area_id or member.probe_area_id,
        image_sha256=payload_sha256,
        image_dhash=payload_sha256[:16],
        raw_staging_path=None,
        raw_deleted_at=now,
        pii_tags_redacted_json=parsed["pii_tags_stripped"],
        extracted_fields_json={
            "amounts": parsed["amounts"],
            "promotion": parsed["promotion_classification"],
            "redacted_text": parsed["redacted_text"],
        },
        qa_status="VALIDATED",
        evidence_id=ev_id,
    )
    db.add(sub)
    db.commit()
    return {
        "submission_id": sub.submission_id,
        "evidence_id": ev_id,
        "pii_tags_redacted": sub.pii_tags_redacted_json,
        "extracted_fields": sub.extracted_fields_json,
        "information_class": InformationClass.PANEL_REPORTED.value,
    }


@router.get("/panel/members/{member_uuid}/export")
def export_panel_member_data(member_uuid: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """PDPL Law No. 30/2018 right of access & data portability for a panel member."""
    member = db.execute(
        select(PanelMember).where(PanelMember.member_uuid == member_uuid)
    ).scalar_one_or_none()
    if member is None:
        raise HTTPException(status_code=404, detail="Panel member not found.")

    consents = db.execute(select(PanelConsent).where(PanelConsent.member_uuid == member_uuid)).scalars().all()
    subs = db.execute(select(PanelSubmission).where(PanelSubmission.member_uuid == member_uuid)).scalars().all()

    return {
        "pdpl_right": "Data Access & Portability (Bahrain Law No. 30 of 2018)",
        "member": {
            "member_uuid": member.member_uuid,
            "governorate": member.governorate,
            "primary_platform_id": member.primary_platform_id,
            "preferred_language": member.preferred_language,
            "is_active": member.is_active,
        },
        "consents": [
            {
                "consent_id": c.consent_id,
                "consent_version": c.consent_version,
                "accepted_at": c.accepted_at,
                "revoked_at": c.revoked_at,
            }
            for c in consents
        ],
        "submissions": [
            {
                "submission_id": s.submission_id,
                "platform_id": s.platform_id,
                "submission_type": s.submission_type,
                "qa_status": s.qa_status,
                "pii_tags_redacted": s.pii_tags_redacted_json,
                "extracted_fields": s.extracted_fields_json,
            }
            for s in subs
        ],
    }


@router.delete("/panel/members/{member_uuid}")
def revoke_and_erase_panel_member(member_uuid: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """PDPL right to revoke consent and erase panel member submissions."""
    member = db.execute(
        select(PanelMember).where(PanelMember.member_uuid == member_uuid)
    ).scalar_one_or_none()
    if member is None:
        raise HTTPException(status_code=404, detail="Panel member not found.")

    now = datetime.now(timezone.utc)
    member.is_active = False
    consents = db.execute(select(PanelConsent).where(PanelConsent.member_uuid == member_uuid)).scalars().all()
    for c in consents:
        if c.revoked_at is None:
            c.revoked_at = now

    subs = db.execute(select(PanelSubmission).where(PanelSubmission.member_uuid == member_uuid)).scalars().all()
    for s in subs:
        s.raw_staging_path = None
        s.redacted_artifact_path = None
        s.raw_deleted_at = now
        s.extracted_fields_json = {"erased_under_pdpl": True}
        s.qa_status = "ERASED_PDPL"

    write_audit_log(
        db=db,
        actor_id=member_uuid,
        action="PANEL_CONSENT_REVOKED_AND_ERASED",
        entity_type="PanelMember",
        entity_id=member_uuid,
        payload={"submissions_erased": len(subs)},
    )
    db.commit()
    return {
        "member_uuid": member_uuid,
        "status": "REVOKED_AND_ERASED",
        "submissions_erased": len(subs),
        "revoked_at": now.isoformat(),
    }


@router.post("/custodian/merchants")
def register_custodian_merchant(
    body: CustodianMerchantCreateRequest,
    claims: dict[str, Any] = Depends(_require_custodian_role),
    cdb: Session = Depends(get_custodian_db),
) -> dict[str, Any]:
    """Register participating merchant strictly inside isolated Law 31/2018 Custodian Enclave."""
    existing = cdb.execute(
        select(CustodianMerchant).where(CustodianMerchant.merchant_id == body.merchant_id)
    ).scalar_one_or_none()
    if existing is None:
        existing = CustodianMerchant(
            merchant_id=body.merchant_id,
            parent_cr_group_id=body.parent_cr_group_id,
            brand_name=body.brand_name,
            category=body.category,
            governorate=body.governorate,
            connector_type=body.connector_type,
            status="ACTIVE",
        )
        cdb.add(existing)
        cdb.commit()
    return {
        "merchant_id": existing.merchant_id,
        "parent_cr_group_id": existing.parent_cr_group_id,
        "brand_name": existing.brand_name,
        "category": existing.category,
        "registered_by": claims["sub"],
    }


@router.post("/custodian/orders")
def ingest_custodian_order(
    body: CustodianOrderCreateRequest,
    claims: dict[str, Any] = Depends(_require_custodian_role),
    cdb: Session = Depends(get_custodian_db),
) -> dict[str, Any]:
    """Ingest historical merchant order metrics inside Custodian Enclave (strips consumer PII)."""
    try:
        row = ingest_merchant_order_record(cdb, body.model_dump(mode="python"))
        cdb.commit()
    except Exception as exc:
        cdb.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "record_id": row.record_id,
        "merchant_id": row.merchant_id,
        "period_end": row.period_end,
        "ingested_by": claims["sub"],
    }


@router.post("/custodian/release")
def release_safe_custodian_aggregates(
    claims: dict[str, Any] = Depends(_require_custodian_role),
    cdb: Session = Depends(get_custodian_db),
    mdb: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run Law No. 31/2018 safe-harbor check (>=5 CR groups, <=35% dominance, >=30d lag) and export."""
    res = export_safe_aggregates(cdb, mdb, actor_id=claims["sub"])
    cdb.commit()
    mdb.commit()
    return res
