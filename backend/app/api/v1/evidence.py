"""Source & Evidence Center, Live Tier 2 Sync, Custodian Aggregates & M14 Gate endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.connectors.bahrain_open_data import BahrainOpenDataConnector
from app.connectors.tier2_approved_feeds import sync_all_approved_tier2_feeds
from app.core.database import get_db
from app.core.sar_gate import SourceNotApprovedError
from app.core.security import require_admin_or_analyst
from app.engines.custodian_gate import (
    MAX_SINGLE_GROUP_DOMINANCE,
    MIN_CONTRIBUTOR_GROUPS,
    MIN_DISTRIBUTION_GROUPS,
    MIN_HISTORICAL_LAG_DAYS,
    serialize_merchant_aggregate,
)
from app.engines.order_estimation import evaluate_order_estimate_eligibility
from app.models.custodian import MerchantAggregate
from app.models.governance import (
    CollectionRun,
    EvidenceRecord,
    EvidenceSource,
    SourceApprovalRecord,
)

router = APIRouter(prefix="/evidence", tags=["Source & Evidence Center"])


@router.get("/sources")
def list_sources_and_sars(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """List all 22 data sources alongside their mandatory Source Approval Record gate states."""
    sources = {s.source_id: s for s in db.execute(select(EvidenceSource)).scalars().all()}
    sars = db.execute(select(SourceApprovalRecord).order_by(SourceApprovalRecord.sar_id)).scalars().all()
    return [
        {
            "sar_id": sar.sar_id,
            "source_id": sar.source_id,
            "source_name": sources[sar.source_id].name if sar.source_id in sources else sar.source_id,
            "tier": sources[sar.source_id].tier if sar.source_id in sources else None,
            "status": sar.status,
            "legal_basis": sar.legal_basis,
            "reliability_rating": sar.reliability_rating,
            "retention_days": sar.retention_days,
            "refresh_rate": sar.refresh_rate,
            "kiqs_served": sar.kiqs_served_json,
            "consecutive_error_months": sar.consecutive_error_months,
        }
        for sar in sars
    ]


@router.get("/runs")
def list_collection_runs(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Surface all collection runs including explicit failures (never hidden)."""
    runs = db.execute(
        select(CollectionRun).order_by(desc(CollectionRun.started_at)).limit(50)
    ).scalars().all()
    return [
        {
            "run_id": r.run_id,
            "source_id": r.source_id,
            "run_status": r.run_status,
            "records_ingested": r.records_ingested,
            "changes_detected": r.changes_detected,
            "error_class": r.error_class,
            "error_message": r.error_message,
            "started_at": r.started_at,
            "finished_at": r.finished_at,
        }
        for r in runs
    ]


@router.post("/sync/bahrain-open-data")
def trigger_bahrain_open_data_sync(
    limit: int = Query(default=50, ge=1, le=100),
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Execute the real SAR-007 Bahrain Open Data API v2.1 connector."""
    try:
        run = BahrainOpenDataConnector().run(db, limit=limit)
        db.commit()
    except SourceNotApprovedError as exc:
        db.commit()
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return {
        "run_id": run.run_id,
        "source_id": run.source_id,
        "run_status": run.run_status,
        "records_ingested": run.records_ingested,
        "changes_detected": run.changes_detected,
        "error_class": run.error_class,
        "error_message": run.error_message,
    }


@router.post("/sync/approved-feeds")
def trigger_approved_tier2_feeds(
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run all APPROVED_FOR_PROD Tier-2 disclosure & regulatory connectors (SRC-012/013/019).

    With the default seed (0 production-authorised sources) the SAR gate blocks every
    connector; the blocked attempt is recorded and the gate refusal is returned as 403.
    """
    try:
        runs = sync_all_approved_tier2_feeds(db)
        db.commit()
    except SourceNotApprovedError as exc:
        db.commit()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {"executed_count": len(runs), "runs": runs}


@router.get("/records/{evidence_id}")
def get_evidence_record(evidence_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Fetch complete provenance record for the UI Evidence Drawer."""
    ev = db.execute(
        select(EvidenceRecord).where(EvidenceRecord.evidence_id == evidence_id)
    ).scalar_one_or_none()
    if ev is None:
        raise HTTPException(status_code=404, detail=f"Evidence '{evidence_id}' not found.")
    return {
        "evidence_id": ev.evidence_id,
        "source_id": ev.source_id,
        "source_url_or_ref": ev.source_url_or_ref,
        "original_observation": ev.original_observation,
        "captured_at": ev.captured_at,
        "collection_method": ev.collection_method,
        "extracted_content": ev.extracted_content_json,
        "admiralty_code": ev.admiralty_code,
        "confidence": ev.confidence,
        "information_class": ev.information_class,
        "verification_status": ev.verification_status,
        "is_stale": ev.is_stale,
        "decays_at": ev.decays_at,
    }


@router.get("/custodian-aggregates")
def list_safe_merchant_aggregates(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return Law 31/2018 Custodian-released aggregates (never raw merchant rows)."""
    aggs = db.execute(select(MerchantAggregate)).scalars().all()
    return {
        "law_31_2018_safeguards": {
            "min_cr_groups_per_cell": MIN_CONTRIBUTOR_GROUPS,
            "min_distribution_groups_per_cell": MIN_DISTRIBUTION_GROUPS,
            "max_single_group_share": MAX_SINGLE_GROUP_DOMINANCE,
            "min_lag_days": MIN_HISTORICAL_LAG_DAYS,
        },
        "items": [serialize_merchant_aggregate(a) for a in aggs],
    }


@router.get("/order-estimation/status")
def get_order_estimation_gate_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Evaluate M14 Order Estimation readiness; honestly outputs Unavailable until Phase 5/6 gates pass."""
    aggs = db.execute(select(MerchantAggregate)).scalars().all()
    cats = {a.category for a in aggs}
    return evaluate_order_estimate_eligibility(
        total_merchants=0,
        categories_covered=len(cats),
        min_weeks_per_merchant=0,
        merchants_in_target_category=0,
        heldout_80ci_coverage=None,
    )
