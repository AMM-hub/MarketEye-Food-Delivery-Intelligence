"""Stage 1+ AI Report Writer (Daily/Weekly/Monthly/Quarterly), Citation Validator, PDF & Delivery."""

from datetime import datetime, timezone
from io import BytesIO
import re
from typing import Any

from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.enums import InformationClass, RunStatus
from app.core.security import write_audit_log
from app.engines.opportunity_and_prediction import evaluate_prediction_gate, find_market_opportunities
from app.engines.order_estimation import evaluate_order_estimate_eligibility
from app.models.expansion import ReportDelivery
from app.models.governance import (
    CollectionRun,
    DetectedChange,
    EvidenceRecord,
    IntelligenceSignal,
)
from app.models.platforms import CorporateDisclosure, MerchantProgram
from app.models.reports import AgentRun, IntelligenceReport

_SPECULATIVE_RE = re.compile(
    r"\b(?:probably|likely|might|predicted|forecast|estimated|suggests)\b", re.IGNORECASE
)
_NUMERIC_RANGE_RE = re.compile(r"\d+\s*(?:to|-|–)\s*\d+|\[\s*\d+\s*,\s*\d+\s*\]")
_PANEL_N_RE = re.compile(r"\bn\s*=\s*\d+", re.IGNORECASE)


class ReportClaim(BaseModel):
    """Strict Pydantic schema for every statement in an AI-generated report."""

    section_key: str
    statement_en: str
    statement_ar: str
    information_class: InformationClass
    cited_evidence_ids: list[str] = Field(default_factory=list)
    alternative_explanations: str | None = None


class StructuredReportDraft(BaseModel):
    """Complete structured report payload checked by Citation Validator."""

    report_type: str  # DAILY / WEEKLY / MONTHLY / QUARTERLY
    period_label: str
    title_en: str
    title_ar: str
    top_developments: list[ReportClaim]
    sections: dict[str, list[ReportClaim]]
    collection_health_summary: str


def validate_report_draft(db: Session, draft: StructuredReportDraft) -> list[str]:
    """Deterministically reject drafts with uncited claims, bad evidence IDs, or mixed classes."""
    errors: list[str] = []
    known_ids = set(db.execute(select(EvidenceRecord.evidence_id)).scalars().all())

    all_claims = list(draft.top_developments)
    for sec_claims in draft.sections.values():
        all_claims.extend(sec_claims)

    for idx, claim in enumerate(all_claims):
        if claim.information_class == InformationClass.UNAVAILABLE:
            continue

        if not claim.cited_evidence_ids:
            errors.append(f"Claim #{idx} ({claim.section_key}) has zero cited_evidence_ids.")
        else:
            missing = [eid for eid in claim.cited_evidence_ids if eid not in known_ids]
            if missing:
                errors.append(f"Claim #{idx} ({claim.section_key}) cites non-existent evidence_ids: {missing}")

        if claim.information_class in (InformationClass.VERIFIED, InformationClass.OBSERVED):
            if _SPECULATIVE_RE.search(claim.statement_en):
                errors.append(
                    f"Claim #{idx} ({claim.section_key}) mixes {claim.information_class.value} with speculative language."
                )

        if claim.information_class == InformationClass.PANEL_REPORTED and not _PANEL_N_RE.search(claim.statement_en):
            errors.append(f"Claim #{idx} ({claim.section_key}) is Panel-reported without panel sample size 'n = X'.")

        if claim.information_class == InformationClass.ESTIMATED and not _NUMERIC_RANGE_RE.search(claim.statement_en):
            errors.append(f"Claim #{idx} ({claim.section_key}) is Estimated without uncertainty range.")

        if claim.information_class == InformationClass.HYPOTHESIS and not claim.alternative_explanations:
            errors.append(f"Claim #{idx} ({claim.section_key}) is Hypothesis without alternative_explanations.")

    return errors


def _no_change_claim(section_key: str) -> ReportClaim:
    return ReportClaim(
        section_key=section_key,
        statement_en="No change detected.",
        statement_ar="لم يتم رصد أي تغيير.",
        information_class=InformationClass.UNAVAILABLE,
    )


def build_report_draft(
    db: Session,
    report_type: str = "DAILY",
) -> StructuredReportDraft:
    """Assemble structured evidence-linked draft without writing DB rows (reused by gold eval)."""
    now = datetime.now(timezone.utc)
    rtype = report_type.upper()
    period_label = now.strftime("%Y-%m") if rtype == "MONTHLY" else (
        f"{now.year}-Q{((now.month - 1) // 3) + 1}" if rtype == "QUARTERLY" else now.strftime("%Y-%m-%d")
    )

    signals = db.execute(
        select(IntelligenceSignal).order_by(desc(IntelligenceSignal.novelty_score)).limit(5)
    ).scalars().all()

    top_devs: list[ReportClaim] = []
    for sig in signals:
        try:
            ic = InformationClass(sig.information_class)
        except ValueError:
            ic = InformationClass.VERIFIED
        top_devs.append(
            ReportClaim(
                section_key="top_developments",
                statement_en=f"{sig.title_en}: {sig.summary_en}",
                statement_ar=f"{sig.title_ar}: {sig.summary_ar}",
                information_class=ic,
                cited_evidence_ids=list(sig.evidence_ids_json),
                alternative_explanations=(
                    "Alternative explanations tracked in alert disproof rule."
                    if ic == InformationClass.HYPOTHESIS
                    else None
                ),
            )
        )

    programs = db.execute(select(MerchantProgram).limit(5)).scalars().all()
    m19_claims = [
        ReportClaim(
            section_key="platform_strategy",
            statement_en=f"{p.platform_id}: {p.title_en} — {p.terms_summary}",
            statement_ar=f"{p.platform_id}: {p.title_ar}",
            information_class=InformationClass(p.information_class),
            cited_evidence_ids=[p.evidence_id],
        )
        for p in programs
    ] or [_no_change_claim("platform_strategy")]

    changes = db.execute(
        select(DetectedChange).order_by(desc(DetectedChange.detected_at)).limit(5)
    ).scalars().all()
    change_claims = [
        ReportClaim(
            section_key="detected_changes",
            statement_en=f"{c.entity_type} {c.entity_id} {c.field_name}: {c.previous_value} -> {c.new_value}",
            statement_ar=f"تغيير في {c.entity_type} ({c.field_name}): {c.previous_value} -> {c.new_value}",
            information_class=InformationClass.OBSERVED,
            cited_evidence_ids=[c.evidence_id],
        )
        for c in changes
    ] or [_no_change_claim("detected_changes")]

    sections: dict[str, list[ReportClaim]] = {
        "platform_strategy": m19_claims,
        "detected_changes": change_claims,
    }

    if rtype in ("MONTHLY", "QUARTERLY"):
        opp_res = find_market_opportunities(db)
        opp_claims: list[ReportClaim] = []
        for opp in opp_res["opportunities"][:3]:
            ev_ids = [eid for eid in opp["supporting_evidence_ids"] if eid]
            if not ev_ids:
                continue
            opp_claims.append(
                ReportClaim(
                    section_key="opportunities_and_positioning",
                    statement_en=opp["statement_en"],
                    statement_ar=opp["statement_ar"],
                    information_class=InformationClass.HYPOTHESIS,
                    cited_evidence_ids=ev_ids,
                    alternative_explanations=opp["alternative_explanations"],
                )
            )
        sections["opportunities_and_positioning"] = opp_claims or [_no_change_claim("opportunities_and_positioning")]

    if rtype == "QUARTERLY":
        disclosures = db.execute(select(CorporateDisclosure).limit(8)).scalars().all()
        disc_claims = [
            ReportClaim(
                section_key="corporate_disclosure_digest",
                statement_en=(
                    f"{d.platform_id} ({d.exchange}, {d.period_label}, scope={d.scope_level}, "
                    f"bahrain_broken_out={d.bahrain_broken_out}): {d.metric_name} = {d.metric_value}. {d.scope_caveat}"
                ),
                statement_ar=(
                    f"إفصاح {d.platform_id} ({d.period_label}، النطاق: {d.scope_level}): {d.metric_name} = {d.metric_value}"
                ),
                information_class=InformationClass.VERIFIED,
                cited_evidence_ids=[d.evidence_id],
            )
            for d in disclosures
        ]
        sections["corporate_disclosure_digest"] = disc_claims or [_no_change_claim("corporate_disclosure_digest")]

        m14_gate = evaluate_order_estimate_eligibility(0, 0, 0, 0, None)
        m18_gate = evaluate_prediction_gate(db)
        sections["order_estimation_and_forecasts"] = [
            ReportClaim(
                section_key="order_estimation_and_forecasts",
                statement_en=f"M14 Order Estimation: {m14_gate['message']} | M18 Forecasts: {m18_gate['message']}",
                statement_ar="تقديرات الطلب والتوقعات التنافسية غير متاحة حالياً لعدم استيفاء عتبات التحقق المرجعي.",
                information_class=InformationClass.UNAVAILABLE,
            )
        ]

    failed_runs = db.execute(
        select(CollectionRun).where(
            CollectionRun.run_status.in_([
                RunStatus.SOURCE_UNAVAILABLE.value,
                RunStatus.COLLECTION_FAILED.value,
                RunStatus.ACCESS_DENIED.value,
            ])
        )
    ).scalars().all()
    health_msg = (
        f"{len(failed_runs)} collection run(s) logged explicit failure/blocker states."
        if failed_runs
        else "All executed approved collection runs succeeded cleanly."
    )

    return StructuredReportDraft(
        report_type=rtype,
        period_label=period_label,
        title_en=f"MARKET EYE {rtype.title()} Intelligence Brief — {period_label}",
        title_ar=f"ملخص الذكاء التنافسي MARKET EYE ({rtype}) — {period_label}",
        top_developments=top_devs,
        sections=sections,
        collection_health_summary=health_msg,
    )


def generate_stage1_report(
    db: Session,
    tenant_id: str,
    report_type: str = "DAILY",
    agent_name: str = "Stage1ReportWriter",
) -> IntelligenceReport:
    """Generate Daily, Weekly, Monthly, or Quarterly evidence-cited report passing Citation Validator."""
    draft = build_report_draft(db, report_type=report_type)
    errors = validate_report_draft(db, draft)
    passed = len(errors) == 0

    db.add(AgentRun(
        agent_name=agent_name,
        prompt_version="deterministic-pydantic-v2",
        validator_status="PASSED" if passed else "REJECTED",
        citation_errors_count=len(errors),
    ))

    report = IntelligenceReport(
        tenant_id=tenant_id,
        report_type=draft.report_type,
        period_label=draft.period_label,
        title_en=draft.title_en,
        title_ar=draft.title_ar,
        report_json=draft.model_dump(mode="json"),
        validator_passed=passed,
        validator_errors_json=errors,
    )
    db.add(report)
    db.flush()
    return report


def dispatch_report_delivery(
    db: Session,
    *,
    report_id: str,
    channel: str,
    recipient_ref: str,
    opt_in_verified: bool = False,
    actor_id: str = "system-dispatcher",
) -> ReportDelivery:
    """Deliver report to Dashboard, PDF, Email, or opt-in gated WhatsApp Business Platform."""
    ch = channel.upper()
    if ch == "WHATSAPP_BUSINESS" and not opt_in_verified:
        status = "BLOCKED_NO_OPT_IN"
        detail = "Blocked: Directive v2 allows WhatsApp delivery ONLY via official Business Platform with verified opt-in."
    elif ch in ("DASHBOARD", "PDF"):
        status = "DISPATCHED"
        detail = f"Available via {ch} artifact endpoint."
    elif ch == "EMAIL":
        status = "QUEUED_DRY_RUN"
        detail = f"Prepared bilingual email digest for {recipient_ref} (dry-run queue)."
    else:
        status = "QUEUED_DRY_RUN"
        detail = f"Queued for official WhatsApp Business Platform template delivery to opted-in recipient {recipient_ref}."

    delivery = ReportDelivery(
        report_id=report_id,
        channel=ch,
        recipient_ref=recipient_ref,
        opt_in_verified=opt_in_verified,
        status=status,
        detail=detail,
    )
    db.add(delivery)
    write_audit_log(
        db=db,
        actor_id=actor_id,
        action=f"REPORT_DELIVERY_{status}",
        entity_type="IntelligenceReport",
        entity_id=report_id,
        payload={"channel": ch, "recipient_ref": recipient_ref, "opt_in_verified": opt_in_verified},
    )
    db.flush()
    return delivery


def render_report_pdf(report: IntelligenceReport) -> bytes:
    """Render structured intelligence report to an evidence-linked PDF document."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _width, height = A4
    y = height - 22 * mm

    def _line(text: str, font: str = "Helvetica", size: int = 10, step: float = 5.5 * mm) -> None:
        nonlocal y
        if y < 20 * mm:
            c.showPage()
            y = height - 22 * mm
        c.setFont(font, size)
        c.drawString(18 * mm, y, text[:105])
        y -= step

    _line(report.title_en, font="Helvetica-Bold", size=14, step=8 * mm)
    _line(
        f"Report ID: {report.report_id} | Period: {report.period_label} | Validator Passed: {report.validator_passed}",
        size=9,
        step=7 * mm,
    )

    payload = report.report_json
    _line("TOP INTELLIGENCE DEVELOPMENTS", font="Helvetica-Bold", size=11, step=6 * mm)
    for item in payload.get("top_developments", []):
        cites = ", ".join(item.get("cited_evidence_ids", [])) or "N/A"
        _line(f"[{item.get('information_class')}] {item.get('statement_en')}", size=9)
        _line(f"   Evidence: {cites}", size=8, step=5 * mm)

    for sec_name, items in payload.get("sections", {}).items():
        _line(sec_name.upper().replace("_", " "), font="Helvetica-Bold", size=11, step=6 * mm)
        for item in items:
            cites = ", ".join(item.get("cited_evidence_ids", [])) or "None"
            _line(f"[{item.get('information_class')}] {item.get('statement_en')} (Ref: {cites})", size=9)

    _line("COLLECTION HEALTH", font="Helvetica-Bold", size=11, step=6 * mm)
    _line(payload.get("collection_health_summary", ""), size=9)

    c.save()
    return buf.getvalue()
