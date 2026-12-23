"""Runtime Source Approval Record (SAR) gate enforcing Directive v2 Rule 2."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import SARStatus


class SourceNotApprovedError(PermissionError):
    """Raised when a connector attempts to run without APPROVED_FOR_PROD SAR clearance."""

    def __init__(self, source_id: str, current_status: str):
        self.source_id = source_id
        self.current_status = current_status
        super().__init__(
            f"Source '{source_id}' blocked by Source Approval Gate (current status: {current_status})."
        )


def enforce_sar_approved(db: Session, source_id: str) -> None:
    """Assert that source_id has an active APPROVED_FOR_PROD Source Approval Record."""
    from app.models.governance import SourceApprovalRecord

    sar = db.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == source_id)
    ).scalar_one_or_none()

    if sar is None:
        raise SourceNotApprovedError(source_id=source_id, current_status="MISSING_SAR")

    if sar.status != SARStatus.APPROVED_FOR_PROD.value:
        raise SourceNotApprovedError(source_id=source_id, current_status=sar.status)
