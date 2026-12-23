"""Automated Directive v2 Kill Criteria & 8-Week MVP Value Governance Evaluator."""

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import RunStatus, SARStatus
from app.models.governance import (
    AlertFeedback,
    AuditLog,
    CollectionRun,
    IntelligenceSignal,
    KIQ,
    SourceApprovalRecord,
)


def evaluate_kill_criteria(db: Session, now: datetime | None = None) -> dict[str, Any]:
    """Evaluate all Directive v2 kill rules and MVP 8-week operational health."""
    ref_now = now or datetime.now(timezone.utc)

    # 1. Source kill criteria: >= 2 consecutive error months OR suspended
    sars = db.execute(select(SourceApprovalRecord).order_by(SourceApprovalRecord.sar_id)).scalars().all()
    source_flags = []
    for sar in sars:
        if sar.consecutive_error_months >= 2 or sar.status == SARStatus.SUSPENDED_OR_KILLED.value:
            source_flags.append({
                "source_id": sar.source_id,
                "sar_id": sar.sar_id,
                "status": sar.status,
                "consecutive_error_months": sar.consecutive_error_months,
                "recommendation": "DROP_OR_REMAIN_KILLED",
            })

    # 2. Module / alert usefulness kill criterion: < 20% useful over >= 5 votes
    signals = {s.signal_id: s for s in db.execute(select(IntelligenceSignal)).scalars().all()}
    feedbacks = db.execute(select(AlertFeedback)).scalars().all()

    by_mod: dict[str, list[str]] = {}
    acted_on_total = 0
    useful_total = 0
    for fb in feedbacks:
        if fb.feedback_type == "Acted on":
            acted_on_total += 1
        if fb.feedback_type in ("Acted on", "Noted"):
            useful_total += 1
        sig = signals.get(fb.signal_id)
        if sig:
            by_mod.setdefault(sig.module_id, []).append(fb.feedback_type)

    module_flags = []
    for mod_id, votes in sorted(by_mod.items()):
        u_pct = round(sum(1 for v in votes if v in ("Acted on", "Noted")) / len(votes) * 100.0, 1)
        if len(votes) >= 5 and u_pct < 20.0:
            module_flags.append({
                "module_id": mod_id,
                "votes_count": len(votes),
                "useful_pct": u_pct,
                "recommendation": "RETUNE_OR_RETIRE",
            })

    # 3. KIQ staleness criterion: no answer / activity for >= 180 days (two quarters)
    stale_cutoff = ref_now - timedelta(days=180)
    kiqs = db.execute(select(KIQ).order_by(KIQ.kiq_id)).scalars().all()
    stale_kiqs = []
    for k in kiqs:
        if k.last_answered_at is not None:
            answered = k.last_answered_at if k.last_answered_at.tzinfo else k.last_answered_at.replace(tzinfo=timezone.utc)
            if answered < stale_cutoff:
                stale_kiqs.append({"kiq_id": k.kiq_id, "last_answered_at": answered.isoformat()})

    # 4. MVP 8-week success metrics check
    runs = db.execute(select(CollectionRun)).scalars().all()
    total_runs = len(runs)
    succeeded_runs = sum(1 for r in runs if r.run_status in (RunStatus.SUCCEEDED_WITH_CHANGES.value, RunStatus.SUCCEEDED_NO_CHANGE.value))
    collection_success_pct = round((succeeded_runs / total_runs) * 100.0, 1) if total_runs else None
    overall_useful_pct = round((useful_total / len(feedbacks)) * 100.0, 1) if feedbacks else None

    compliance_incidents = db.execute(
        select(AuditLog).where(AuditLog.action.in_(["LAW_31_2018_VIOLATION", "PDPL_INCIDENT"]))
    ).scalars().all()

    return {
        "evaluated_at": ref_now.isoformat(),
        "mvp_success_criteria": {
            "collection_success_pct": collection_success_pct,
            "collection_target_pct": 95.0,
            "decisions_acted_on": acted_on_total,
            "decisions_target": 3,
            "alert_useful_pct": overall_useful_pct,
            "alert_useful_target_pct": 40.0,
            "compliance_incidents": len(compliance_incidents),
        },
        "kill_triggers": {
            "sources_flagged": source_flags,
            "modules_flagged_under_20pct": module_flags,
            "kiqs_unused_two_quarters": stale_kiqs,
        },
    }
