"""Prefect 3 orchestration flows (Daily, Weekly Sunday, Monthly 1st Sunday, Quarterly)."""

from datetime import date, datetime, timezone
from typing import Any, Callable

try:
    from prefect import flow, task
except ImportError:
    def flow(name: str | None = None, **_kwargs: Any) -> Callable:
        def _decorator(fn: Callable) -> Callable:
            return fn
        return _decorator

    def task(name: str | None = None, **_kwargs: Any) -> Callable:
        def _decorator(fn: Callable) -> Callable:
            return fn
        return _decorator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.bahrain_open_data import BahrainOpenDataConnector
from app.connectors.tier2_approved_feeds import sync_all_approved_tier2_feeds
from app.core.config import get_settings
from app.core.database import MainSessionLocal
from app.core.security import verify_audit_log_chain
from app.engines.admiralty import scan_decayed_evidence
from app.engines.entity_review_assistant import scan_and_propose_review_pairs
from app.engines.governance_kill_criteria import evaluate_kill_criteria
from app.engines.redaction import purge_expired_raw_images
from app.engines.report_writer import generate_stage1_report
from app.models.governance import Tenant
from app.models.platforms import EventCalendar


def resolve_active_slot_regime(db: Session, target_date: date | None = None) -> str:
    """Return 'RAMADAN' during Ramadan 1448 AH (Feb 8 - Mar 8, 2027) else 'STANDARD'."""
    d = target_date or datetime.now(timezone.utc).date()
    override = db.execute(
        select(EventCalendar).where(
            EventCalendar.country_code == "BH",
            EventCalendar.start_date <= d,
            EventCalendar.end_date >= d,
            EventCalendar.slot_regime_override.is_not(None),
        )
    ).scalar_one_or_none()
    return override.slot_regime_override if override else "STANDARD"


@task(name="sync-bahrain-open-data", retries=2, retry_delay_seconds=10)
def task_sync_open_data(limit: int = 100) -> dict[str, Any]:
    """Run Tier 2 Bahrain Open Data connector + approved Tier-2 feeds inside managed DB transaction."""
    with MainSessionLocal() as db:
        run = BahrainOpenDataConnector().run(db, limit=limit)
        tier2 = sync_all_approved_tier2_feeds(db)
        db.commit()
        return {
            "run_id": run.run_id,
            "run_status": run.run_status,
            "records_ingested": run.records_ingested,
            "changes_detected": run.changes_detected,
            "tier2_approved_runs": tier2,
        }


@task(name="decay-and-purge-retention")
def task_decay_and_purge() -> dict[str, int]:
    """Run evidence confidence decay and <=30d M20 raw staging image purge."""
    settings = get_settings()
    with MainSessionLocal() as db:
        staled = scan_decayed_evidence(db)
        purged = purge_expired_raw_images(
            db, settings.raw_panel_staging_dir, max_age_days=settings.raw_panel_retention_days
        )
        db.commit()
        return {"evidence_decayed": staled, "raw_panel_images_purged": purged}


@task(name="stage2-entity-candidate-scan")
def task_scan_stage2_candidates() -> dict[str, Any]:
    """Propose uncertain restaurant branch review pairs without ever auto-merging."""
    with MainSessionLocal() as db:
        res = scan_and_propose_review_pairs(db)
        db.commit()
        return res


@task(name="governance-kill-criteria-and-chain-audit")
def task_audit_governance_and_chain() -> dict[str, Any]:
    """Verify hash-chained audit logs and compute Directive v2 kill-criteria health."""
    with MainSessionLocal() as db:
        chain = verify_audit_log_chain(db)
        kc = evaluate_kill_criteria(db)
        return {"audit_chain": chain, "kill_criteria": kc}


@task(name="generate-scheduled-brief")
def task_generate_brief(report_type: str = "DAILY") -> list[dict[str, Any]]:
    """Generate daily/weekly/monthly/quarterly reports for active tenants using Stage 1 AI Report Writer."""
    results: list[dict[str, Any]] = []
    with MainSessionLocal() as db:
        tenants = db.execute(select(Tenant).where(Tenant.is_active.is_(True))).scalars().all()
        for t in tenants:
            rep = generate_stage1_report(db, tenant_id=t.id, report_type=report_type)
            results.append({
                "tenant_id": t.id,
                "report_id": rep.report_id,
                "report_type": rep.report_type,
                "validator_passed": rep.validator_passed,
            })
        db.commit()
    return results


@flow(name="market-eye-scheduled-orchestration")
def market_eye_daily_flow(
    sync_open_data: bool = True,
    target_date: date | None = None,
) -> dict[str, Any]:
    """Cadence-aware Prefect 3 flow: Daily 08:00 AST + Sunday Weekly + Monthly + Quarterly."""
    d = target_date or datetime.now(timezone.utc).date()
    maintenance = task_decay_and_purge()
    open_data = task_sync_open_data(limit=100) if sync_open_data else None
    stage2_scan = task_scan_stage2_candidates()
    audit_status = task_audit_governance_and_chain()

    reports: dict[str, Any] = {"DAILY": task_generate_brief("DAILY")}
    # Sunday == 6 in Python weekday()
    if d.weekday() == 6:
        reports["WEEKLY"] = task_generate_brief("WEEKLY")
        if d.day <= 7:
            reports["MONTHLY"] = task_generate_brief("MONTHLY")
            if d.month in (1, 4, 7, 10):
                reports["QUARTERLY"] = task_generate_brief("QUARTERLY")

    return {
        "run_date": d.isoformat(),
        "maintenance": maintenance,
        "open_data": open_data,
        "stage2_scan": stage2_scan,
        "audit_status": audit_status,
        "reports": reports,
    }
