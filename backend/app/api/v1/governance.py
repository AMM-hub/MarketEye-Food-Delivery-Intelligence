"""Governance, Point-in-Time History, Kill Criteria, Gold Eval & Staged AI Agents endpoints."""

from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin_or_analyst, verify_audit_log_chain, write_audit_log
from app.engines.gold_eval import run_all_gold_evaluations
from app.engines.governance_kill_criteria import evaluate_kill_criteria
from app.engines.history_reconstructor import reconstruct_market_as_of
from app.engines.staged_agents import (
    get_agent_registry_status,
    propose_source_via_research_agent,
    run_chief_intelligence_analyst,
)
from app.models.expansion import IncidentRecord
from app.schemas.api import IncidentCreateRequest, ResearchSourceProposalRequest

router = APIRouter(prefix="/governance", tags=["History, Kill Criteria, Gold Eval & Staged AI Agents"])


@router.get("/history/snapshot")
def get_historical_market_state(
    as_of: date = Query(default=date(2026, 12, 12)),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Reconstruct market state cleanly as of any past date without look-ahead leakage."""
    return reconstruct_market_as_of(db, as_of=as_of)


@router.get("/kill-criteria")
def get_kill_criteria_audit(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return Directive v2 source/module/KIQ kill triggers & 8-week MVP health scores."""
    return evaluate_kill_criteria(db)


@router.get("/gold-eval")
def get_gold_evaluation_report(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Execute live verification across all 5 Directive v2 gold datasets."""
    return run_all_gold_evaluations(db)


@router.get("/agents")
def list_staged_ai_agents(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Return all Stage 1-3 AI agents, triggers, least-privilege rules & latest run statuses."""
    return get_agent_registry_status(db)


@router.post("/agents/research/propose-source")
def invoke_research_agent_proposal(
    body: ResearchSourceProposalRequest,
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run Stage 2 Research Agent; strictly forces status=PENDING_LEGAL_COUNSEL (never activates)."""
    try:
        res = propose_source_via_research_agent(
            db,
            source_id=body.source_id,
            name=body.name,
            tier=body.tier,
            endpoint_or_ref=body.endpoint_or_ref,
            proposed_legal_basis=body.proposed_legal_basis,
            rationale=body.rationale,
        )
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return res


@router.post("/agents/chief/reconcile")
def invoke_chief_intelligence_analyst(
    tenant_id: str = Query(default="TENANT-MODE-C"),
    report_type: str = Query(default="MONTHLY", pattern="^(DAILY|WEEKLY|MONTHLY|QUARTERLY)$"),
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run Stage 3 Chief Intelligence Analyst orchestrating specialist agents into a cited brief."""
    res = run_chief_intelligence_analyst(db, tenant_id=tenant_id, report_type=report_type)
    db.commit()
    return res


@router.get("/audit-logs/verify")
def verify_hash_chained_audit_log(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Cryptographically verify the entire append-only SHA-256 audit log chain."""
    return verify_audit_log_chain(db)


@router.get("/incidents")
def list_incident_records(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """List PDPL & compliance incident response records."""
    rows = db.execute(select(IncidentRecord).order_by(desc(IncidentRecord.detected_at))).scalars().all()
    return [
        {
            "incident_id": r.incident_id,
            "title": r.title,
            "severity": r.severity,
            "incident_type": r.incident_type,
            "owner_name": r.owner_name,
            "personal_data_affected": r.personal_data_affected,
            "detected_at": r.detected_at,
            "pdpa_72h_deadline_utc": r.pdpa_72h_deadline_utc,
            "status": r.status,
            "summary": r.summary,
        }
        for r in rows
    ]


@router.post("/incidents")
def log_incident_record(
    body: IncidentCreateRequest,
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Register an incident and compute mandatory 72-hour Bahrain PDPA notification deadline if PII involved."""
    now = datetime.now(timezone.utc)
    deadline = (now + timedelta(hours=72)) if body.personal_data_affected else None
    inc = IncidentRecord(
        title=body.title,
        severity=body.severity,
        incident_type=body.incident_type,
        owner_name=body.owner_name,
        personal_data_affected=body.personal_data_affected,
        detected_at=now,
        pdpa_72h_deadline_utc=deadline,
        status="OPEN",
        summary=body.summary,
    )
    db.add(inc)
    db.flush()
    write_audit_log(
        db=db,
        actor_id=body.owner_name,
        action="INCIDENT_LOGGED",
        entity_type="IncidentRecord",
        entity_id=inc.incident_id,
        payload={"severity": body.severity, "personal_data_affected": body.personal_data_affected},
    )
    db.commit()
    return {
        "incident_id": inc.incident_id,
        "title": inc.title,
        "severity": inc.severity,
        "incident_type": inc.incident_type,
        "owner_name": inc.owner_name,
        "personal_data_affected": inc.personal_data_affected,
        "detected_at": inc.detected_at,
        "pdpa_72h_deadline_utc": inc.pdpa_72h_deadline_utc,
        "status": inc.status,
        "summary": inc.summary,
    }
