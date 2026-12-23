"""Stage 1 AI Reports & Evidence-Linked Bilingual PDF Download endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_admin_or_analyst
from app.engines.report_writer import (
    dispatch_report_delivery,
    generate_stage1_report,
    render_report_pdf,
)
from app.models.expansion import ReportDelivery
from app.models.reports import IntelligenceReport
from app.schemas.api import GenerateReportRequest, ReportDeliveryRequest

router = APIRouter(prefix="/reports", tags=["Reports & Stage 1 AI"])


@router.get("")
def list_reports(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """List generated daily/weekly intelligence reports."""
    rows = db.execute(
        select(IntelligenceReport).order_by(desc(IntelligenceReport.generated_at)).limit(30)
    ).scalars().all()
    return [
        {
            "report_id": r.report_id,
            "tenant_id": r.tenant_id,
            "report_type": r.report_type,
            "period_label": r.period_label,
            "title_en": r.title_en,
            "title_ar": r.title_ar,
            "validator_passed": r.validator_passed,
            "validator_errors": r.validator_errors_json,
            "report_json": r.report_json,
            "generated_at": r.generated_at,
        }
        for r in rows
    ]


@router.post("/generate")
def create_report(
    body: GenerateReportRequest,
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run Stage 1 AI Report Writer + Citation Validator on current DB evidence."""
    rep = generate_stage1_report(db, tenant_id=body.tenant_id, report_type=body.report_type)
    db.commit()
    return {
        "report_id": rep.report_id,
        "report_type": rep.report_type,
        "title_en": rep.title_en,
        "title_ar": rep.title_ar,
        "validator_passed": rep.validator_passed,
        "validator_errors": rep.validator_errors_json,
        "report_json": rep.report_json,
        "generated_at": rep.generated_at,
    }


@router.get("/{report_id}/pdf")
def download_report_pdf(report_id: str, db: Session = Depends(get_db)) -> Response:
    """Export report as an evidence-cited PDF artifact."""
    rep = db.execute(
        select(IntelligenceReport).where(IntelligenceReport.report_id == report_id)
    ).scalar_one_or_none()
    if rep is None:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")
    pdf_bytes = render_report_pdf(rep)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="market_eye_{report_id}.pdf"'},
    )


@router.post("/{report_id}/deliver")
def deliver_report(
    report_id: str,
    body: ReportDeliveryRequest,
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Dispatch report via Dashboard, PDF, Email, or opt-in gated WhatsApp Business Platform."""
    rep = db.execute(
        select(IntelligenceReport).where(IntelligenceReport.report_id == report_id)
    ).scalar_one_or_none()
    if rep is None:
        raise HTTPException(status_code=404, detail=f"Report '{report_id}' not found.")

    delivery = dispatch_report_delivery(
        db,
        report_id=report_id,
        channel=body.channel,
        recipient_ref=body.recipient_ref,
        opt_in_verified=body.opt_in_verified,
    )
    db.commit()
    return {
        "delivery_id": delivery.delivery_id,
        "report_id": delivery.report_id,
        "channel": delivery.channel,
        "recipient_ref": delivery.recipient_ref,
        "opt_in_verified": delivery.opt_in_verified,
        "status": delivery.status,
        "detail": delivery.detail,
        "created_at": delivery.created_at,
    }


@router.get("/{report_id}/deliveries")
def list_report_deliveries(report_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """List delivery ledger records for a report."""
    rows = db.execute(
        select(ReportDelivery)
        .where(ReportDelivery.report_id == report_id)
        .order_by(desc(ReportDelivery.created_at))
    ).scalars().all()
    return [
        {
            "delivery_id": d.delivery_id,
            "channel": d.channel,
            "recipient_ref": d.recipient_ref,
            "opt_in_verified": d.opt_in_verified,
            "status": d.status,
            "detail": d.detail,
            "created_at": d.created_at,
        }
        for d in rows
    ]
