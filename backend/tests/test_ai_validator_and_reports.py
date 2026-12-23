"""Tests for Stage 1 AI Citation/Class Validator, Gold QA, and ReportLab PDF generation."""

import json
from pathlib import Path

from app.core.enums import InformationClass
from app.engines.report_writer import (
    ReportClaim,
    StructuredReportDraft,
    generate_stage1_report,
    render_report_pdf,
    validate_report_draft,
)

GOLD_DIR = Path(__file__).resolve().parent.parent / "gold_datasets"


def test_citation_validator_rejects_uncited_and_mixed_claims(db_sessions):
    mdb, _ = db_sessions
    bad_draft = StructuredReportDraft(
        report_type="DAILY",
        period_label="2026-12-12",
        title_en="Bad Draft",
        title_ar="مسودة",
        top_developments=[
            # 1. Missing citation
            ReportClaim(
                section_key="top_developments",
                statement_en="PearlDrop captured 40% share.",
                statement_ar="استحوذت بيرل دروب على 40%.",
                information_class=InformationClass.VERIFIED,
                cited_evidence_ids=[],
            ),
            # 2. Speculative language mixed into Observed class
            ReportClaim(
                section_key="top_developments",
                statement_en="SwiftBite will probably cut delivery fees next week.",
                statement_ar="من المحتمل أن تخفض سويفت بايت الرسوم.",
                information_class=InformationClass.OBSERVED,
                cited_evidence_ids=["EVID-VER-SWB-Q2-2026"],
            ),
            # 3. Panel claim missing sample size n
            ReportClaim(
                section_key="top_developments",
                statement_en="Panel users saw free delivery banners.",
                statement_ar="شاهد المشاركون عروض توصيل مجاني.",
                information_class=InformationClass.PANEL_REPORTED,
                cited_evidence_ids=["EVID-VER-PRD-LAUNCH"],
            ),
        ],
        sections={},
        collection_health_summary="ok",
    )
    errors = validate_report_draft(mdb, bad_draft)
    assert len(errors) == 3


def test_stage1_report_writer_passes_validator_and_exports_pdf(db_sessions):
    mdb, _ = db_sessions
    rep = generate_stage1_report(mdb, tenant_id="TENANT-MODE-C", report_type="DAILY")
    assert rep.validator_passed is True
    assert rep.validator_errors_json == []

    pdf_bytes = render_report_pdf(rep)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000


def test_gold_qa_benchmark_zero_unsupported_claims(db_sessions):
    mdb, _ = db_sessions
    qa_items = json.loads((GOLD_DIR / "analyst_qa_gold.json").read_text(encoding="utf-8"))
    # Ensure Stage 1 writer never introduces unsupported claims across verified DB context
    rep = generate_stage1_report(mdb, tenant_id="TENANT-MODE-C", report_type="WEEKLY")
    assert rep.validator_passed is True
    assert len(qa_items) >= 4
