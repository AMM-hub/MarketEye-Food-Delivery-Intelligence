"""Executive Overview, KIQs & Alert Decision Tracking endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import OperatingMode, RunStatus, SARStatus
from app.core.security import require_authenticated_claims, resolve_operating_mode, write_audit_log
from app.models.governance import (
    AlertFeedback,
    CollectionRun,
    EvidenceRecord,
    IntelligenceSignal,
    KIQ,
    SourceApprovalRecord,
)
from app.models.platforms import EventCalendar, Platform
from app.models.reports import IntelligenceReport
from app.models.restaurants import RestaurantBranch
from app.pipelines.flows import resolve_active_slot_regime
from app.schemas.api import AlertFeedbackRequest

router = APIRouter(tags=["Overview, KIQs & Alerts"])


@router.get("/overview")
def get_executive_overview(
    mode: OperatingMode = Depends(resolve_operating_mode),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Executive overview metrics strictly grounded in DB state (zero fake numbers)."""
    all_kiqs = db.execute(select(KIQ)).scalars().all()
    mode_kiqs = [k for k in all_kiqs if mode.value in k.operating_modes_json]

    platforms = db.execute(select(Platform)).scalars().all()
    live_platforms = [p for p in platforms if p.status == "LIVE" and p.in_mvp_probes]

    signals = db.execute(
        select(IntelligenceSignal).order_by(desc(IntelligenceSignal.novelty_score)).limit(5)
    ).scalars().all()

    failed_runs = db.execute(
        select(CollectionRun).where(
            CollectionRun.run_status.in_([
                RunStatus.SOURCE_UNAVAILABLE.value,
                RunStatus.COLLECTION_FAILED.value,
                RunStatus.ACCESS_DENIED.value,
            ])
        ).order_by(desc(CollectionRun.started_at)).limit(10)
    ).scalars().all()

    sars = db.execute(select(SourceApprovalRecord)).scalars().all()
    approved_sars = sum(1 for s in sars if s.status == SARStatus.APPROVED_FOR_PROD.value)

    feedback_rows = db.execute(select(AlertFeedback)).scalars().all()
    useful_count = sum(1 for f in feedback_rows if f.feedback_type in ("Acted on", "Noted"))
    useful_pct = round((useful_count / len(feedback_rows)) * 100, 1) if feedback_rows else None

    branches_count = db.execute(select(func.count()).select_from(RestaurantBranch)).scalar_one()
    evidence_count = db.execute(select(func.count()).select_from(EvidenceRecord)).scalar_one()
    latest_report = db.execute(
        select(IntelligenceReport).order_by(desc(IntelligenceReport.generated_at)).limit(1)
    ).scalar_one_or_none()
    events = db.execute(select(EventCalendar)).scalars().all()

    return {
        "operating_mode": mode.value,
        "active_slot_regime": resolve_active_slot_regime(db),
        "kpis": {
            "kiqs_active_in_mode": len(mode_kiqs),
            "kiqs_in_mvp": sum(1 for k in mode_kiqs if k.in_mvp),
            "live_mvp_platforms": len(live_platforms),
            "canonical_branches_seeded": branches_count,
            "evidence_records_count": evidence_count,
            "sars_approved": approved_sars,
            "sars_total": len(sars),
            "alert_feedback_total": len(feedback_rows),
            "alert_useful_pct": useful_pct,
        },
        "top_signals": [
            {
                "signal_id": s.signal_id,
                "kiq_id": s.kiq_id,
                "module_id": s.module_id,
                "severity": s.severity,
                "title_en": s.title_en,
                "title_ar": s.title_ar,
                "summary_en": s.summary_en,
                "summary_ar": s.summary_ar,
                "information_class": s.information_class,
                "confidence": s.confidence,
                "evidence_ids": s.evidence_ids_json,
            }
            for s in signals
        ],
        "collection_failures": [
            {
                "run_id": r.run_id,
                "source_id": r.source_id,
                "run_status": r.run_status,
                "error_class": r.error_class,
                "error_message": r.error_message,
                "started_at": r.started_at,
            }
            for r in failed_runs
        ],
        "latest_report_id": latest_report.report_id if latest_report else None,
        "upcoming_events": [
            {
                "event_id": e.event_id,
                "name_en": e.name_en,
                "name_ar": e.name_ar,
                "start_date": e.start_date,
                "end_date": e.end_date,
                "slot_regime_override": e.slot_regime_override,
                "is_projected": e.is_projected,
            }
            for e in events
        ],
    }


@router.get("/kiqs")
def list_kiqs(
    mode: OperatingMode = Depends(resolve_operating_mode),
    mvp_only: bool = False,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """List KIQs scoped to active OperatingMode."""
    rows = db.execute(select(KIQ).order_by(KIQ.kiq_id)).scalars().all()
    out = []
    for k in rows:
        if mode.value not in k.operating_modes_json:
            continue
        if mvp_only and not k.in_mvp:
            continue
        out.append({
            "kiq_id": k.kiq_id,
            "operating_modes": k.operating_modes_json,
            "question_en": k.question_en,
            "question_ar": k.question_ar,
            "decision_informed": k.decision_informed,
            "owner_name": k.owner_name,
            "owner_role": k.owner_role,
            "cadence": k.cadence,
            "fed_by_modules": k.fed_by_modules_json,
            "in_mvp": k.in_mvp,
            "status": k.status,
            "last_answered_at": k.last_answered_at,
        })
    return out


@router.get("/alerts")
def list_alerts(db: Session = Depends(get_db)) -> dict[str, Any]:
    """List intelligence alerts with feedback tallies and kill-rule status (<20% useful)."""
    signals = db.execute(
        select(IntelligenceSignal).order_by(desc(IntelligenceSignal.novelty_score))
    ).scalars().all()
    feedbacks = db.execute(select(AlertFeedback)).scalars().all()

    by_sig: dict[str, list[dict[str, Any]]] = {}
    for fb in feedbacks:
        by_sig.setdefault(fb.signal_id, []).append({
            "feedback_id": fb.feedback_id,
            "feedback_type": fb.feedback_type,
            "note": fb.note,
            "created_at": fb.created_at,
        })

    total_fb = len(feedbacks)
    useful = sum(1 for f in feedbacks if f.feedback_type in ("Acted on", "Noted"))
    acted_on = sum(1 for f in feedbacks if f.feedback_type == "Acted on")
    useful_pct = round((useful / total_fb) * 100, 1) if total_fb else None

    return {
        "summary": {
            "total_feedback": total_fb,
            "acted_on_count": acted_on,
            "useful_pct": useful_pct,
            "kill_threshold_pct": 20.0,
            "kill_warning": (useful_pct is not None and useful_pct < 20.0),
        },
        "items": [
            {
                "signal_id": s.signal_id,
                "kiq_id": s.kiq_id,
                "module_id": s.module_id,
                "severity": s.severity,
                "title_en": s.title_en,
                "title_ar": s.title_ar,
                "summary_en": s.summary_en,
                "summary_ar": s.summary_ar,
                "why_it_fired": s.why_it_fired,
                "what_would_disprove": s.what_would_disprove,
                "information_class": s.information_class,
                "confidence": s.confidence,
                "evidence_ids": s.evidence_ids_json,
                "feedback_history": by_sig.get(s.signal_id, []),
            }
            for s in signals
        ],
    }


@router.post("/alerts/{signal_id}/feedback")
def submit_alert_feedback(
    signal_id: str,
    body: AlertFeedbackRequest,
    mode: OperatingMode = Depends(resolve_operating_mode),
    claims: dict[str, Any] = Depends(require_authenticated_claims),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Record Acted on / Noted / Not useful decision feedback on an alert."""
    sig = db.execute(select(IntelligenceSignal).where(IntelligenceSignal.signal_id == signal_id)).scalar_one_or_none()
    if sig is None:
        raise HTTPException(status_code=404, detail=f"Signal '{signal_id}' not found.")

    actor = claims["sub"]
    tenant_id = f"TENANT-{mode.value.replace('_', '-')}"
    fb = AlertFeedback(
        signal_id=signal_id,
        tenant_id=tenant_id,
        user_id=actor,
        feedback_type=body.feedback_type,
        note=body.note,
    )
    db.add(fb)
    write_audit_log(
        db, actor, "ALERT_FEEDBACK_RECORDED", "IntelligenceSignal", signal_id,
        {"feedback_type": body.feedback_type, "note": body.note},
    )
    db.commit()
    return {"feedback_id": fb.feedback_id, "signal_id": signal_id, "feedback_type": body.feedback_type}
