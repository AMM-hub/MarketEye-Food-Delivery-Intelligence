"""SAR-gated connector framework with explicit collection run failure tracking."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import RunStatus
from app.core.sar_gate import SourceNotApprovedError, enforce_sar_approved
from app.models.governance import CollectionJob, CollectionRun


class GatedConnector:
    """Base connector guaranteeing SAR gate enforcement and explicit run-state logging."""

    source_id: str = ""
    job_name: str = ""

    def run(self, db: Session, **kwargs: Any) -> CollectionRun:
        """Check SAR gate, execute subclass fetch, and record explicit RunStatus."""
        job = self._ensure_job(db)
        run = CollectionRun(
            job_id=job.job_id,
            source_id=self.source_id,
            run_status=RunStatus.COLLECTION_FAILED.value,
        )
        db.add(run)
        db.flush()

        try:
            enforce_sar_approved(db, self.source_id)
            result = self.execute(db, **kwargs)
            run.run_status = result["run_status"]
            run.records_ingested = result.get("records_ingested", 0)
            run.changes_detected = result.get("changes_detected", 0)
            run.error_class = result.get("error_class")
            run.error_message = result.get("error_message")
        except SourceNotApprovedError as exc:
            run.run_status = RunStatus.COLLECTION_FAILED.value
            run.error_class = "SourceNotApprovedError"
            run.error_message = str(exc)
            db.flush()
            raise
        except Exception as exc:  # noqa: BLE001
            run.run_status = RunStatus.SOURCE_UNAVAILABLE.value
            run.error_class = type(exc).__name__
            run.error_message = str(exc)
        finally:
            run.finished_at = datetime.now(timezone.utc)
            db.flush()

        return run

    def execute(self, db: Session, **kwargs: Any) -> dict[str, Any]:
        """Execute source fetch after SAR gate clearance."""
        raise NotImplementedError

    def _ensure_job(self, db: Session) -> CollectionJob:
        job = db.execute(
            select(CollectionJob).where(CollectionJob.job_name == self.job_name)
        ).scalar_one_or_none()
        if job is None:
            job = CollectionJob(
                source_id=self.source_id,
                job_name=self.job_name,
                schedule_cron="0 4 * * 0",
            )
            db.add(job)
            db.flush()
        return job
