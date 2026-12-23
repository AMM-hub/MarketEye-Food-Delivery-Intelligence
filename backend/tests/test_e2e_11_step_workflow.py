"""Directive v2 Mandatory 11-Step End-to-End Scenario Test via FastAPI + Engines."""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import get_custodian_db, get_db
from app.core.enums import RunStatus, SARStatus
from app.main import app
from app.models.base import Base, CustodianBase
from app.models.governance import CollectionJob, CollectionRun, SourceApprovalRecord
from app.models.measurement import BasketObservation
from app.seed.bootstrap import (
    seed_kiqs,
    seed_measurement_design,
    seed_platforms_and_m19,
    seed_sources_and_sars,
    seed_tenants_and_users,
    seed_verified_signals,
)


def test_full_11_step_end_to_end_scenario(tmp_path: Path):
    main_engine = create_engine(f"sqlite:///{tmp_path / 'e2e_main.db'}", connect_args={"check_same_thread": False})
    cust_engine = create_engine(f"sqlite:///{tmp_path / 'e2e_cust.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=main_engine)
    CustodianBase.metadata.create_all(bind=cust_engine)

    MSess = sessionmaker(bind=main_engine, autocommit=False, autoflush=False, expire_on_commit=False)
    CSess = sessionmaker(bind=cust_engine, autocommit=False, autoflush=False, expire_on_commit=False)

    with MSess() as s:
        seed_tenants_and_users(s)
        seed_kiqs(s)
        seed_sources_and_sars(s)
        seed_platforms_and_m19(s)
        seed_measurement_design(s)
        seed_verified_signals(s)
        s.commit()

    def override_main():
        db = MSess()
        try:
            yield db
        finally:
            db.close()

    def override_cust():
        cdb = CSess()
        try:
            yield cdb
        finally:
            cdb.close()

    app.dependency_overrides[get_db] = override_main
    app.dependency_overrides[get_custodian_db] = override_cust

    try:
        client = TestClient(app)
        analyst_tok = client.post("/api/v1/auth/login", json={
            "email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026",
        }).json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {analyst_tok}"}

        # Verify legally gated Tier 4 basket endpoint blocks non-sandbox write before counsel sign-off
        blocked_resp = client.post("/api/v1/baskets/observations", headers=auth_headers, json={
            "platform_id": "PLAT-BH-SWIFTBITE",
            "probe_id": "PRB-BH-02",
            "slot_id": "SLOT-WD-DINNER",
            "basket_id": "BSK-SR-BURGER-1",
            "customer_state": "existing_non_subscriber",
            "item_subtotal": "3.800",
            "delivery_fee": "0.800",
            "is_sandbox": False,
        })
        assert blocked_resp.status_code == 403

        # Steps 1-5: Simulate approved sandbox basket observations across 2 platforms -> Relative Basket Index
        for plat, sub, deliv, cash in [
            ("PLAT-BH-SWIFTBITE", "3.800", "0.800", "0.000"),
            ("PLAT-BH-BAYEXPRESS", "3.600", "0.600", "0.210"),
        ]:
            ok_resp = client.post("/api/v1/baskets/observations", headers=auth_headers, json={
                "platform_id": plat,
                "probe_id": "PRB-BH-02",
                "slot_id": "SLOT-WD-DINNER",
                "basket_id": "BSK-SR-BURGER-1",
                "customer_state": "existing_non_subscriber",
                "item_subtotal": sub,
                "delivery_fee": deliv,
                "cashback_earned_bhd": cash,
                "is_sandbox": True,
            })
            assert ok_resp.status_code == 200

        idx_resp = client.get(
            "/api/v1/baskets/index?probe_id=PRB-BH-02&slot_id=SLOT-WD-DINNER&basket_id=BSK-SR-BURGER-1&customer_state=existing_non_subscriber&include_sandbox=true"
        )
        assert idx_resp.status_code == 200
        assert idx_resp.json()["status"] == "Available"
        assert len(idx_resp.json()["indices"]) == 2

        # Step 6-7: Analyst submits decision tracking feedback on alert -> overview updates
        fb_resp = client.post("/api/v1/alerts/SIG-PEARLDROP-2026/feedback", headers=auth_headers, json={
            "feedback_type": "Acted on",
            "note": "Adjusted SME fee response proposal.",
        })
        assert fb_resp.status_code == 200

        ov_resp = client.get("/api/v1/overview", headers={"X-Tenant-Mode": "MODE_A"})
        assert ov_resp.status_code == 200
        assert ov_resp.json()["kpis"]["alert_useful_pct"] == 100.0

        # Step 8-9: Generate Stage 1 Daily Brief & download PDF
        rep_resp = client.post("/api/v1/reports/generate", headers=auth_headers, json={"report_type": "DAILY", "tenant_id": "TENANT-MODE-A"})
        assert rep_resp.status_code == 200
        rep_data = rep_resp.json()
        assert rep_data["validator_passed"] is True

        pdf_resp = client.get(f"/api/v1/reports/{rep_data['report_id']}/pdf")
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF-")

        # Step 10 (Negative Case A): Collection failure explicitly surfaced in Evidence Center & Overview
        with MSess() as s:
            job = CollectionJob(source_id="SRC-021", job_name="e2e_fail_check", schedule_cron="0 8 * * *")
            s.add(job)
            s.flush()
            s.add(CollectionRun(
                job_id=job.job_id, source_id="SRC-021",
                run_status=RunStatus.ACCESS_DENIED.value,
                error_class="HTTP_403", error_message="WAF blocked automated test",
            ))
            s.commit()

        runs_resp = client.get("/api/v1/evidence/runs")
        assert runs_resp.status_code == 200
        assert any(r["run_status"] == RunStatus.ACCESS_DENIED.value for r in runs_resp.json())

        # Step 11 (Negative Case B): Panel image containing Bahrain phone number is redacted cleanly
        img = Image.new("RGB", (300, 200), color=(255, 255, 255))
        ImageDraw.Draw(img).rectangle((10, 10, 280, 40), fill=(200, 0, 0))
        buf = BytesIO()
        img.save(buf, format="PNG")
        redact_resp = client.post(
            "/api/v1/promotions/panel/redact-image",
            headers=auth_headers,
            files={"file": ("receipt.png", buf.getvalue(), "image/png")},
            data={"ocr_text_hint": "Tel: +973 1000 0000 Order: 5.200 BHD"},
        )
        assert redact_resp.status_code == 200
        rj = redact_resp.json()
        assert "PHONE_BH" in rj["pii_tags_detected"]
        assert "1000" not in rj["redacted_text"]
        assert rj["boxes_masked"] >= 1
    finally:
        app.dependency_overrides.clear()
        main_engine.dispose()
        cust_engine.dispose()
