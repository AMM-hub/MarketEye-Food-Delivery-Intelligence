"""Compliance tests: Law 31/2018 Custodian gate, M20 PII redaction + 30d purge, and SAR gate."""

from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw
import pytest

from app.connectors.base import GatedConnector
from app.core.enums import SARStatus
from app.core.sar_gate import SourceNotApprovedError
from app.engines.custodian_gate import (
    CustodianComplianceError,
    export_safe_aggregates,
    ingest_merchant_order_record,
)
from app.engines.redaction import purge_expired_raw_images, redact_panel_image_bytes
from app.models.custodian import CustodianMerchant
from app.models.governance import EvidenceRecord, SourceApprovalRecord
from app.models.panel import PanelMember, PanelSubmission


def _make_synthetic_receipt_png() -> bytes:
    img = Image.new("RGB", (400, 500), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    # Paint bright red test band in top customer info area (y=10..50) to verify blackout masking
    draw.rectangle((20, 15, 360, 55), fill=(220, 30, 30))
    draw.text((25, 25), "Customer: Ali +973 1000 0000", fill=(255, 255, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_sar_gate_blocks_unapproved_source(db_sessions):
    mdb, _ = db_sessions

    class DummyTier4Connector(GatedConnector):
        source_id = "SRC-021"  # PENDING_LEGAL_COUNSEL in seed
        job_name = "test_blocked_tier4"

        def execute(self, db, **_kwargs):
            return {"run_status": "SUCCEEDED_NO_CHANGE"}

    with pytest.raises(SourceNotApprovedError):
        DummyTier4Connector().run(mdb)


def test_custodian_enforces_five_cr_groups_lag_and_dominance(db_sessions):
    mdb, cdb = db_sessions
    old_start = date.today() - timedelta(days=45)
    old_end = date.today() - timedelta(days=38)

    # Reject future-dated pricing/sales payloads immediately
    cdb.add(CustodianMerchant(
        merchant_id="MERCH-01", parent_cr_group_id="CR-GRP-1",
        brand_name="Brand 1", category="Burgers", governorate="CAPITAL", connector_type="POS_CLOUD_A",
    ))
    cdb.flush()

    with pytest.raises(CustodianComplianceError):
        ingest_merchant_order_record(cdb, {
            "merchant_id": "MERCH-01",
            "platform_id": "PLAT-BH-SWIFTBITE",
            "period_start": date.today(),
            "period_end": date.today() + timedelta(days=7),
            "weekly_orders": 120,
            "gross_sales_bhd": "600.000",
            "net_payout_bhd": "450.000",
        })

    # Test 1: 5 brands all belonging to only 2 CR groups -> MUST BE SUPPRESSED (<5 groups)!
    cdb.add(CustodianMerchant(
        merchant_id="MERCH-02", parent_cr_group_id="CR-GRP-1",
        brand_name="Brand 2 Same Group", category="Burgers", governorate="CAPITAL", connector_type="POS_CLOUD_A",
    ))
    cdb.add(CustodianMerchant(
        merchant_id="MERCH-03", parent_cr_group_id="CR-GRP-2",
        brand_name="Brand 3", category="Burgers", governorate="CAPITAL", connector_type="POS_CLOUD_A",
    ))
    cdb.flush()
    for mid in ("MERCH-01", "MERCH-02", "MERCH-03"):
        ingest_merchant_order_record(cdb, {
            "merchant_id": mid, "platform_id": "PLAT-BH-SWIFTBITE",
            "period_start": old_start, "period_end": old_end,
            "weekly_orders": 100, "gross_sales_bhd": "500.000", "net_payout_bhd": "390.000",
            "customer_phone": "+97310000000",  # Must be stripped at boundary
        })

    res_suppressed = export_safe_aggregates(cdb, mdb, actor_id="test_audit")
    assert res_suppressed["cells_released"] == 0
    assert res_suppressed["cells_suppressed"] == 1

    # Test 2: Add 3 more distinct CR groups (total 5 distinct groups, balanced share <= 35%) -> RELEASED!
    for i in (3, 4, 5):
        mid = f"MERCH-0{i+1}"
        cdb.add(CustodianMerchant(
            merchant_id=mid, parent_cr_group_id=f"CR-GRP-{i}",
            brand_name=f"Brand {i}", category="Burgers", governorate="NORTHERN", connector_type="POS_BRIDGE_B",
        ))
        cdb.flush()
        ingest_merchant_order_record(cdb, {
            "merchant_id": mid, "platform_id": "PLAT-BH-SWIFTBITE",
            "period_start": old_start, "period_end": old_end,
            "weekly_orders": 100, "gross_sales_bhd": "500.000", "net_payout_bhd": "400.000",
        })

    res_released = export_safe_aggregates(cdb, mdb, actor_id="test_audit")
    assert res_released["cells_released"] == 1
    assert res_released["cells_suppressed"] == 0


def test_panel_pii_redaction_and_30_day_raw_purge(db_sessions, tmp_path: Path):
    mdb, _ = db_sessions
    raw_png = _make_synthetic_receipt_png()
    redaction_out = redact_panel_image_bytes(
        raw_png,
        ocr_text_hint="Customer: Ali Mohamed\nPhone: +973 1000 0000\nAddress: Villa 14, Block 338\nCard: **** 4321\nTotal: 4.500 BHD",
    )

    assert "PHONE_BH" in redaction_out["pii_tags_detected"]
    assert "CARD_PAN" in redaction_out["pii_tags_detected"]
    assert "NAME_OR_ADDRESS" in redaction_out["pii_tags_detected"]
    assert "+973" not in redaction_out["redacted_text"]
    assert "1000 0000" not in redaction_out["redacted_text"]

    # Verify black pixels actually overwrote the top PII region of the PNG
    with Image.open(BytesIO(redaction_out["redacted_png_bytes"])) as masked:
        assert masked.getpixel((50, 30)) == (0, 0, 0)

    # Test mandatory 30-day raw image deletion job
    staging_dir = tmp_path / "panel_staging"
    staging_dir.mkdir()
    raw_file = staging_dir / "old_receipt.png"
    raw_file.write_bytes(raw_png)

    mdb.add(PanelMember(
        member_uuid="PM-001", governorate="CAPITAL",
        primary_platform_id="PLAT-BH-SWIFTBITE", is_subscriber=True, preferred_language="en",
    ))
    mdb.add(EvidenceRecord(
        evidence_id="EVID-PANEL-TEST", source_id="SRC-020", country_code="BH",
        source_url_or_ref="panel://PM-001", original_observation="Redacted test submission",
        captured_at=datetime.now(timezone.utc), collection_method="M20_PANEL",
        extracted_content_json={}, reliability="C", credibility=2,
        admiralty_code="C2", confidence="Medium", information_class="Panel-reported",
        verification_status="Panel-reported",
    ))
    mdb.flush()

    old_ts = datetime.now(timezone.utc) - timedelta(days=31)
    mdb.add(PanelSubmission(
        submission_id="SUB-OLD-31D", member_uuid="PM-001", platform_id="PLAT-BH-SWIFTBITE",
        submission_type="RECEIPT", customer_state="subscriber",
        image_sha256=redaction_out["image_sha256"], image_dhash=redaction_out["image_dhash"],
        raw_staging_path=str(raw_file), raw_deleted_at=None,
        pii_tags_redacted_json=redaction_out["pii_tags_detected"],
        extracted_fields_json={"total_payable": "4.500"},
        evidence_id="EVID-PANEL-TEST", created_at=old_ts, updated_at=old_ts,
    ))
    mdb.flush()

    purged_count = purge_expired_raw_images(mdb, staging_dir, max_age_days=30)
    assert purged_count == 1
    assert not raw_file.exists(), "Expired 31-day raw image must be physically deleted!"
