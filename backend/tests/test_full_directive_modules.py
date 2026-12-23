"""End-to-end verification of Full Directive v2 completion modules, agents & compliance APIs."""

from datetime import date, datetime, timezone
from random import Random

from fastapi.testclient import TestClient

from app.core.database import get_custodian_db, get_db
from app.core.enums import InformationClass, SARStatus
from app.engines.order_estimation import (
    fit_and_validate_hierarchical_estimator,
    fit_and_validate_quantile_gbdt_challenger,
    triangulate_platform_volume_views,
)
from app.main import app
from app.models.governance import AlertFeedback, EvidenceRecord, SourceApprovalRecord
from app.models.restaurants import Restaurant, RestaurantBranch, RestaurantBrand


def _build_synthetic_cohort() -> list[dict]:
    rng = Random(991122)
    cats = {"Burgers": 420.0, "Coffee": 510.0, "Arabic Cuisine": 320.0, "Pizza": 360.0}
    rows = []
    idx = 0
    for cat, base in cats.items():
        for _ in range(11):
            idx += 1
            br = 1 if idx % 2 else 2
            noise = rng.uniform(0.85, 1.15)
            rows.append({
                "merchant_id": f"M-{idx:03d}",
                "category": cat,
                "branch_count": br,
                "weekly_orders_history": [round(base * br * noise, 1) for _ in range(12)],
            })
    return rows


def test_m14_challenger_quantile_gbdt_and_triangulation():
    cohort = _build_synthetic_cohort()
    primary = fit_and_validate_hierarchical_estimator(cohort, target_category="Burgers")
    challenger = fit_and_validate_quantile_gbdt_challenger(cohort, target_category="Burgers")
    assert primary["eligible"] is True
    assert challenger["eligible"] is True
    assert 0.75 <= challenger["lmo_80ci_coverage"] <= 0.85

    tri = triangulate_platform_volume_views(
        primary_res=primary,
        challenger_res=challenger,
        panel_platform_shares={"PLAT-BH-SWIFTBITE": 0.5, "PLAT-BH-PEARLDROP": 0.3, "PLAT-BH-DUNEDASH": 0.2},
        top_down_group_ceiling_orders=900_000,
    )
    assert tri["eligible"] is True
    assert tri["information_class"] == InformationClass.ESTIMATED.value
    assert tri["deduplicated_overlap_factor"] < 1.0

    # Must refuse publication if implied total exceeds corporate top-down ceiling
    rejected = triangulate_platform_volume_views(
        primary_res=primary,
        challenger_res=challenger,
        panel_platform_shares={"PLAT-BH-SWIFTBITE": 1.0},
        top_down_group_ceiling_orders=10_000,
    )
    assert rejected["eligible"] is False
    assert rejected["information_class"] == InformationClass.UNAVAILABLE.value


def test_full_directive_apis_agents_compliance_and_pdpl(db_sessions):
    mdb, cdb = db_sessions

    # Seed one real physical restaurant branch so /restaurants/{id} and /governance/history can be tested
    ev = EvidenceRecord(
        evidence_id="EVID-TEST-BR1",
        source_id="SRC-007",
        country_code="BH",
        source_url_or_ref="https://data.gov.bh",
        original_observation="Verified physical branch",
        captured_at=datetime(2026, 12, 10, tzinfo=timezone.utc),
        collection_method="API_GET",
        extracted_content_json={},
        reliability="A",
        credibility=1,
        admiralty_code="A1",
        confidence="High",
        information_class=InformationClass.VERIFIED.value,
        verification_status="Verified",
        related_entity_ids_json=[],
    )
    mdb.add(ev)
    mdb.add(RestaurantBrand(
        brand_id="BRD-TEST-1", name_en="Test Grill", name_ar="مشويات تيست",
        normalized_en="test grill", normalized_ar="مشويات تيست", primary_category="Burgers",
    ))
    mdb.add(Restaurant(
        restaurant_id="REST-TEST-1", brand_id="BRD-TEST-1", country_code="BH",
        is_cloud_kitchen_brand=False, source_id="SRC-007", evidence_id="EVID-TEST-BR1",
    ))
    mdb.add(RestaurantBranch(
        branch_id="BR-TEST-1", restaurant_id="REST-TEST-1", branch_name_en="Test Grill Seef",
        branch_name_ar="تيست السيف", governorate="CAPITAL", block_no=428,
        latitude=26.2335, longitude=50.5378, evidence_id="EVID-TEST-BR1",
    ))
    mdb.commit()

    def _override_main():
        try:
            yield mdb
        finally:
            pass

    def _override_cust():
        try:
            yield cdb
        finally:
            pass

    app.dependency_overrides[get_db] = _override_main
    app.dependency_overrides[get_custodian_db] = _override_cust
    try:
        client = TestClient(app)
        analyst_tok = client.post("/api/v1/auth/login", json={
            "email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026",
        }).json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {analyst_tok}"}

        # 1. M07 Official Social Overview & Short-Video Archive SRC-018 Block
        soc = client.get("/api/v1/social/overview")
        assert soc.status_code == 200
        assert soc.json()["ads_count"] >= 3
        assert soc.json()["short_video_archive_status"] == SARStatus.SUSPENDED_OR_KILLED.value

        sv_post = client.post("/api/v1/social/ads", headers=auth_headers, json={
            "platform_id": "PLAT-BH-PEARLDROP",
            "source_library": "SHORT_VIDEO_AD_ARCHIVE",
            "advertiser_name": "PearlDrop BH",
            "creative_text_en": "Free delivery",
        })
        assert sv_post.status_code == 403

        archive_post = client.post("/api/v1/social/ads", headers=auth_headers, json={
            "platform_id": "PLAT-BH-PEARLDROP",
            "source_library": "SOCIAL_AD_ARCHIVE_A",
            "advertiser_name": "PearlDrop Bahrain",
            "creative_text_en": "Enjoy 25% off Code: PEARL25",
        })
        assert archive_post.status_code == 200
        assert archive_post.json()["budget_disclosed"] is False
        assert archive_post.json()["impressions_disclosed"] is False
        assert archive_post.json()["funding_source"] == "UNDISCLOSED"

        # 2. M09 Redaction-First OCR Extract
        ocr = client.post("/api/v1/social/ocr/extract", headers=auth_headers, json={
            "raw_text": "Customer: Fatima Ali, Phone: +973 1000 0000, IBAN: BH67BMAG00001299123456\nSwiftBite Total: BHD 6.250 Delivery Fee: BHD 0.500",
        })
        assert ocr.status_code == 200
        ocr_data = ocr.json()
        assert "+973" not in ocr_data["redacted_text"]
        assert "BH67BMAG" not in ocr_data["redacted_text"]
        assert ocr_data["detected_platform_id"] == "PLAT-BH-SWIFTBITE"
        assert ocr_data["amounts"]["total_payable_bhd"] == 6.25

        # 3. Canonical Restaurant Profile & Product Match Trap
        prof = client.get("/api/v1/restaurants/REST-TEST-1")
        assert prof.status_code == 200
        assert len(prof.json()["branches"]) == 1

        pm_trap = client.post("/api/v1/restaurants/product-match", headers=auth_headers, json={
            "left_name": "Double Beef Burger", "right_name": "Double Cheese Burger",
            "left_category": "Burgers", "right_category": "Burgers",
        })
        assert pm_trap.status_code == 200
        assert pm_trap.json()["band"] != "AUTO_MATCH"

        # 4. M17 Opportunity Finder & M18 Prediction + Walk-Forward Backtest
        opp = client.get("/api/v1/intelligence/opportunities")
        assert opp.status_code == 200
        assert opp.json()["demand_proven"] is False
        for o in opp.json()["opportunities"]:
            assert o["information_class"] == InformationClass.HYPOTHESIS.value
            assert o["demand_proven"] is False

        pred_gate = client.get("/api/v1/intelligence/predictions")
        assert pred_gate.status_code == 200
        assert pred_gate.json()["eligible"] is False
        assert pred_gate.json()["information_class"] == InformationClass.UNAVAILABLE.value

        bt = client.post("/api/v1/intelligence/predictions/backtest", headers=auth_headers, json={
            "platform_id": "PLAT-BH-PEARLDROP",
            "event_type": "FEE_WAIVER_WAVE",
            "horizon_days": 30,
            "series": [
                {"observed_date": f"2026-0{i}-10", "promo_velocity": 0.9 if i % 2 == 0 else 0.1, "fee_delta": 0.5 if i % 2 == 0 else -0.2, "occurred": (i % 2 == 0)}
                for i in range(1, 9)
            ],
        })
        assert bt.status_code == 200
        assert bt.json()["backtest_passed"] is True
        assert bt.json()["information_class"] == InformationClass.PREDICTION.value

        # 5. Staged AI Agents: ResearchAgent cannot activate + Chief Analyst MONTHLY & QUARTERLY Reports + Delivery Opt-In Guard
        res_ag = client.post("/api/v1/governance/agents/research/propose-source", headers=auth_headers, json={
            "source_id": "SRC-099",
            "name": "Bahrain Chamber Open F&B Bulletin",
            "tier": 2,
            "endpoint_or_ref": "https://bahrainchamber.bh/bulletin",
            "proposed_legal_basis": "Public Chamber Statistics Notice",
            "rationale": "Monitors hospitality openings.",
        })
        assert res_ag.status_code == 200
        assert res_ag.json()["status"] == SARStatus.PENDING_LEGAL_COUNSEL.value
        assert res_ag.json()["can_collect"] is False

        chief = client.post("/api/v1/governance/agents/chief/reconcile?report_type=QUARTERLY", headers=auth_headers)
        assert chief.status_code == 200
        assert chief.json()["validator_passed"] is True
        rep_id = chief.json()["report_id"]

        wa_blocked = client.post(f"/api/v1/reports/{rep_id}/deliver", headers=auth_headers, json={
            "channel": "WHATSAPP_BUSINESS", "recipient_ref": "+97310000001", "opt_in_verified": False,
        })
        assert wa_blocked.status_code == 200
        assert wa_blocked.json()["status"] == "BLOCKED_NO_OPT_IN"

        wa_ok = client.post(f"/api/v1/reports/{rep_id}/deliver", headers=auth_headers, json={
            "channel": "WHATSAPP_BUSINESS", "recipient_ref": "+97310000001", "opt_in_verified": True,
        })
        assert wa_ok.status_code == 200
        assert wa_ok.json()["status"] == "QUEUED_DRY_RUN"

        # 6. History Reconstruction & Kill Criteria & Gold Eval API
        hist = client.get("/api/v1/governance/history/snapshot?as_of=2026-01-10")
        assert hist.status_code == 200
        assert hist.json()["counts_as_of"]["detected_changes"] >= 0

        # Trigger <20% module kill rule explicitly & verify detection
        for i in range(5):
            mdb.add(AlertFeedback(
                signal_id="SIG-PEARLDROP-2026",
                tenant_id="TENANT-MODE-C",
                user_id=f"u-{i}",
                feedback_type="Not useful",
                note="noisy",
            ))
        mdb.commit()
        kc = client.get("/api/v1/governance/kill-criteria")
        assert kc.status_code == 200
        assert any(m["module_id"] == "M19" for m in kc.json()["kill_triggers"]["modules_flagged_under_20pct"])

        ge = client.get("/api/v1/governance/gold-eval")
        assert ge.status_code == 200
        assert ge.json()["all_benchmarks_passed"] is True

        # 7. M20 Panel PDPL Lifecycle: UUID-accessible without staff JWT
        pm = client.post("/api/v1/panel/members", json={
            "governorate": "CAPITAL", "primary_platform_id": "PLAT-BH-SWIFTBITE", "preferred_language": "ar",
        })
        assert pm.status_code == 200
        muuid = pm.json()["member_uuid"]

        blocked_sub = client.post("/api/v1/panel/submissions", json={
            "member_uuid": muuid, "platform_id": "PLAT-BH-SWIFTBITE", "submission_type": "NOTIFICATION",
            "customer_state": "subscriber", "ocr_raw_text": "Free delivery today!", "is_sandbox": False,
        })
        assert blocked_sub.status_code == 403

        sb_sub = client.post("/api/v1/panel/submissions", json={
            "member_uuid": muuid, "platform_id": "PLAT-BH-SWIFTBITE", "submission_type": "NOTIFICATION",
            "customer_state": "subscriber",
            "ocr_raw_text": "Customer: Sara (+973 1000 0000) Free delivery today on SwiftBite!",
            "is_sandbox": True,
        })
        assert sb_sub.status_code == 200
        assert "+973" not in sb_sub.json()["extracted_fields"]["redacted_text"]

        dup_sub = client.post("/api/v1/panel/submissions", json={
            "member_uuid": muuid, "platform_id": "PLAT-BH-SWIFTBITE", "submission_type": "NOTIFICATION",
            "customer_state": "subscriber",
            "ocr_raw_text": "Customer: Sara (+973 1000 0000) Free delivery today on SwiftBite!",
            "is_sandbox": True,
        })
        assert dup_sub.status_code == 409

        exp = client.get(f"/api/v1/panel/members/{muuid}/export")
        assert exp.status_code == 200
        assert len(exp.json()["submissions"]) == 1

        era = client.delete(f"/api/v1/panel/members/{muuid}")
        assert era.status_code == 200
        assert era.json()["status"] == "REVOKED_AND_ERASED"

        # 8. Custodian Enclave RBAC Boundary (Analyst denied 403, Custodian_Operator succeeds)
        cust_tok = client.post("/api/v1/auth/login", json={
            "email": "custodian@marketeye.bh", "password": "MarketEye!Custodian2026",
        }).json()["access_token"]

        denied_cust = client.post(
            "/api/v1/custodian/merchants",
            headers={"Authorization": f"Bearer {analyst_tok}"},
            json={"merchant_id": "M-RBAC-1", "parent_cr_group_id": "CR-1", "category": "Burgers", "governorate": "CAPITAL"},
        )
        assert denied_cust.status_code == 403

        ok_cust = client.post(
            "/api/v1/custodian/merchants",
            headers={"Authorization": f"Bearer {cust_tok}"},
            json={"merchant_id": "M-RBAC-1", "parent_cr_group_id": "CR-1", "brand_name": "Grill One", "category": "Burgers", "governorate": "CAPITAL"},
        )
        assert ok_cust.status_code == 200

        ok_ord = client.post(
            "/api/v1/custodian/orders",
            headers={"Authorization": f"Bearer {cust_tok}"},
            json={
                "merchant_id": "M-RBAC-1",
                "platform_id": "PLAT-BH-SWIFTBITE",
                "period_start": "2026-10-01",
                "period_end": "2026-10-07",
                "weekly_orders": 120,
                "gross_sales_bhd": "950.000",
                "net_payout_bhd": "740.000",
                "customer_phone": "+97310000000",
            },
        )
        assert ok_ord.status_code == 200
        assert "record_id" in ok_ord.json()

        ok_rel = client.post("/api/v1/custodian/release", headers={"Authorization": f"Bearer {cust_tok}"})
        assert ok_rel.status_code == 200
        # Only 1 group in test cell -> suppressed under Law 31/2018 <5 groups safeguard
        assert ok_rel.json()["cells_suppressed"] >= 1
    finally:
        app.dependency_overrides.clear()
