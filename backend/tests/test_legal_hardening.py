"""Legal hardening regression tests: SAR gates, robots.txt, domain isolation, auth/RBAC, SHOWCASE_READONLY, secrets, LLM gate & 30d purge."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select

from app.connectors.bahrain_open_data import BahrainOpenDataConnector
from app.connectors.base import GatedConnector
from app.connectors.public_website import PublicWebsiteConnector
from app.connectors.tier2_approved_feeds import (
    CorporateDisclosureFeedConnector,
    FoursquarePlacesConnector,
    OfficialAnnouncementsConnector,
    OfficialGazetteConnector,
    OverturePlacesConnector,
)
from app.core.config import DEFAULT_DEV_JWT_SECRET, Settings, get_settings
from app.core.database import get_custodian_db, get_db
from app.core.enums import RunStatus, SARStatus
from app.core.sar_gate import SourceNotApprovedError
from app.engines.analyst_qa import answer_analyst_question
from app.main import app
from app.models.governance import EvidenceRecord, SourceApprovalRecord, User
from app.models.panel import PanelMember, PanelSubmission
from app.pipelines import flows
from app.seed.bootstrap import seed_tenants_and_users

from urllib.parse import urlparse

_FORBIDDEN_PLATFORM_DOMAINS = (
    "swiftbite",
    "dunedash",
    "pearldrop",
    "bayexpress",
    "coralrunner",
    "oasisedge",
    "gulfcart",
)
_ALLOWED_OUTBOUND_HOSTS = (
    "data.gov.bh",
    "opensource.foursquare.com",
    "overturemaps.org",
    "example.bh",
    "llm.invalid",
)


def _override_deps(mdb, cdb):
    def _o_main():
        try:
            yield mdb
        finally:
            pass

    def _o_cust():
        try:
            yield cdb
        finally:
            pass

    app.dependency_overrides[get_db] = _o_main
    app.dependency_overrides[get_custodian_db] = _o_cust


def test_all_unapproved_sars_raise_source_not_approved_error(db_sessions):
    mdb, _ = db_sessions
    unapproved = mdb.execute(
        select(SourceApprovalRecord).where(
            SourceApprovalRecord.status != SARStatus.APPROVED_FOR_PROD.value
        )
    ).scalars().all()
    assert len(unapproved) >= 10

    for sar in unapproved:
        executed = {"called": False}

        class _ProbeConnector(GatedConnector):
            source_id = sar.source_id
            job_name = f"test_gate_{sar.source_id}"

            def execute(self, db, **_kwargs):
                executed["called"] = True
                return {"run_status": RunStatus.SUCCEEDED_NO_CHANGE.value}

        with pytest.raises(SourceNotApprovedError):
            _ProbeConnector().run(mdb)
        assert executed["called"] is False, f"{sar.source_id} executed despite status {sar.status}"


def test_robots_txt_disallow_returns_access_denied_without_fetching_target(db_sessions, monkeypatch):
    mdb, _ = db_sessions
    sar = mdb.execute(
        select(SourceApprovalRecord).where(SourceApprovalRecord.source_id == "SRC-014")
    ).scalar_one()
    sar.status = SARStatus.APPROVED_FOR_PROD.value
    mdb.commit()

    requested_urls: list[str] = []

    class _MockResponse:
        def __init__(self, status_code: int, text: str):
            self.status_code = status_code
            self.text = text

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("err", request=None, response=None)

    def _fake_get(self, url, *args, **kwargs):
        requested_urls.append(str(url))
        if str(url).endswith("/robots.txt"):
            return _MockResponse(200, "User-agent: *\nDisallow: /private-menu/\n")
        raise AssertionError(f"Target page must NOT be fetched when robots.txt disallows it: {url}")

    monkeypatch.setattr(httpx.Client, "get", _fake_get)
    run = PublicWebsiteConnector().run(
        mdb,
        target_url="https://example.bh/private-menu/items",
        entity_key="WEB-TEST-1",
    )
    assert run.run_status == RunStatus.ACCESS_DENIED.value
    assert run.error_class == "RobotsTxtDisallowed"
    assert requested_urls == ["https://example.bh/robots.txt"]


def test_no_outbound_http_to_delivery_platform_domains(db_sessions, monkeypatch):
    mdb, _ = db_sessions
    # Test-only SAR promotion in isolated temp DB to verify mocked outbound HTTP domain isolation
    for sar in mdb.execute(
        select(SourceApprovalRecord).where(
            SourceApprovalRecord.source_id.in_(
                ("SRC-007", "SRC-009", "SRC-010", "SRC-012", "SRC-013", "SRC-019")
            )
        )
    ).scalars().all():
        sar.status = SARStatus.APPROVED_FOR_PROD.value
    mdb.commit()

    seen_urls: list[str] = []

    class _OkResp:
        status_code = 200
        text = ""

        def raise_for_status(self):
            return None

        def json(self):
            return {"total_count": 0, "results": []}

    def _record_and_stub(self, url, *args, **kwargs):
        u = str(url)
        seen_urls.append(u)
        return _OkResp()

    monkeypatch.setattr(httpx.Client, "get", _record_and_stub)
    monkeypatch.setattr(httpx.Client, "post", _record_and_stub)

    BahrainOpenDataConnector().run(mdb, limit=5)
    FoursquarePlacesConnector().run(mdb, records=[])
    OverturePlacesConnector().run(mdb, records=[])
    CorporateDisclosureFeedConnector().run(mdb)
    OfficialAnnouncementsConnector().run(mdb, announcements=[])
    OfficialGazetteConnector().run(mdb, notices=[])
    answer_analyst_question(mdb, "Is OasisEdge live in Bahrain?", use_llm_if_configured=True)

    @contextmanager
    def _fake_session_ctx():
        yield mdb

    monkeypatch.setattr(flows, "MainSessionLocal", _fake_session_ctx)
    flows.market_eye_daily_flow(sync_open_data=False)

    assert len(seen_urls) >= 1
    for url in seen_urls:
        low = url.lower()
        host = (urlparse(url).hostname or "").lower()
        for banned in _FORBIDDEN_PLATFORM_DOMAINS:
            assert banned not in low, f"Forbidden outbound request to platform domain '{banned}': {url}"
        assert (
            host in _ALLOWED_OUTBOUND_HOSTS or host.endswith(".demo.example")
        ), f"Outbound URL host '{host}' is not in approved open-data/test allowlist: {url}"


def test_write_routes_require_auth_and_admin_or_analyst_rbac(db_sessions):
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)

        # Unauthenticated requests to write routes must return 401
        unauth_cases = [
            ("POST", "/api/v1/baskets/observations", {"platform_id": "PLAT-BH-SWIFTBITE", "probe_id": "PRB-BH-02", "slot_id": "SLOT-WD-DINNER", "basket_id": "BSK-SR-BURGER-1", "customer_state": "existing_non_subscriber", "item_subtotal": "3.000", "delivery_fee": "0.500", "is_sandbox": True}),
            ("POST", "/api/v1/coverage/scan-candidates", None),
            ("POST", "/api/v1/coverage/review-queue/pair-x/resolve", {"decision": "REJECTED", "reason": "test"}),
            ("POST", "/api/v1/coverage/merges/merge-x/undo", {"reason": "test"}),
            ("POST", "/api/v1/evidence/sync/bahrain-open-data", None),
            ("POST", "/api/v1/evidence/sync/approved-feeds", None),
            ("POST", "/api/v1/reports/generate", {"report_type": "DAILY", "tenant_id": "TENANT-MODE-C"}),
            ("POST", "/api/v1/governance/incidents", {"title": "t", "severity": "LOW", "incident_type": "COMPLIANCE_ALERT", "owner_name": "o", "personal_data_affected": False, "summary": "s"}),
            ("POST", "/api/v1/governance/agents/chief/reconcile", None),
            ("POST", "/api/v1/alerts/SIG-PEARLDROP-2026/feedback", {"feedback_type": "Noted"}),
            ("POST", "/api/v1/intelligence/qa", {"question": "status?"}),
            ("POST", "/api/v1/intelligence/sentiment/analyze", {"text": "good food"}),
            ("POST", "/api/v1/promotions/classify", {"text": "free delivery"}),
            ("POST", "/api/v1/promotions/panel/redact-text", {"raw_text": "test"}),
            ("POST", "/api/v1/restaurants/product-match", {"left_name": "a", "right_name": "b", "left_category": "Burgers", "right_category": "Burgers"}),
            ("POST", "/api/v1/social/ocr/extract", {"raw_text": "Total BHD 4.000"}),
            ("POST", "/api/v1/social/agent/run", None),
            ("POST", "/api/v1/order-estimation/validate-benchmark", None),
        ]
        for method, path, body in unauth_cases:
            resp = client.request(method, path, json=body)
            assert resp.status_code == 401, f"{method} {path} expected 401, got {resp.status_code}"

        # Custodian_Operator must receive 403 on ADMIN/ANALYST-only governance/sync/report/coverage routes
        cust_tok = client.post("/api/v1/auth/login", json={
            "email": "custodian@marketeye.bh", "password": "MarketEye!Custodian2026",
        }).json()["access_token"]
        cust_headers = {"Authorization": f"Bearer {cust_tok}"}

        for path, body in [
            ("/api/v1/evidence/sync/approved-feeds", None),
            ("/api/v1/evidence/sync/bahrain-open-data", None),
            ("/api/v1/coverage/review-queue/pair-x/resolve", {"decision": "REJECTED", "reason": "test"}),
            ("/api/v1/coverage/merges/merge-x/undo", {"reason": "test"}),
            ("/api/v1/reports/generate", {"report_type": "DAILY", "tenant_id": "TENANT-MODE-C"}),
            ("/api/v1/governance/incidents", {"title": "t", "severity": "LOW", "incident_type": "COMPLIANCE_ALERT", "owner_name": "o", "personal_data_affected": False, "summary": "s"}),
            ("/api/v1/governance/agents/chief/reconcile", None),
        ]:
            resp = client.post(path, headers=cust_headers, json=body)
            assert resp.status_code == 403, f"Custodian_Operator on {path} expected 403, got {resp.status_code}"

        # PDPL member-rights routes stay UUID-accessible without JWT
        pm = client.post("/api/v1/panel/members", json={
            "governorate": "CAPITAL", "primary_platform_id": "PLAT-BH-SWIFTBITE", "preferred_language": "en",
        })
        assert pm.status_code == 200
        muuid = pm.json()["member_uuid"]
        assert client.get(f"/api/v1/panel/members/{muuid}/export").status_code == 200
        assert client.delete(f"/api/v1/panel/members/{muuid}").status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_showcase_readonly_blocks_all_write_routes_except_login(db_sessions, monkeypatch):
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    monkeypatch.setenv("SHOWCASE_READONLY", "true")
    get_settings.cache_clear()
    try:
        client = TestClient(app)

        # Login remains allowed
        login_resp = client.post("/api/v1/auth/login", json={
            "email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026",
        })
        assert login_resp.status_code == 200
        tok = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}

        # GET read endpoints remain allowed
        assert client.get("/api/v1/overview").status_code == 200

        # All write methods including PDPL member POST/DELETE must return 403 {"detail": "read-only showcase mode"}
        for method, path, body in [
            ("POST", "/api/v1/panel/members", {"governorate": "CAPITAL", "primary_platform_id": "PLAT-BH-SWIFTBITE", "preferred_language": "en"}),
            ("DELETE", "/api/v1/panel/members/some-uuid", None),
            ("POST", "/api/v1/alerts/SIG-PEARLDROP-2026/feedback", {"feedback_type": "Noted"}),
            ("POST", "/api/v1/reports/generate", {"report_type": "DAILY", "tenant_id": "TENANT-MODE-C"}),
            ("POST", "/api/v1/evidence/sync/approved-feeds", None),
            ("POST", "/api/v1/intelligence/qa", {"question": "status?"}),
        ]:
            resp = client.request(method, path, headers=headers, json=body)
            assert resp.status_code == 403, f"{method} {path} expected 403 in showcase mode, got {resp.status_code}"
            assert resp.json() == {"detail": "read-only showcase mode"}
    finally:
        get_settings.cache_clear()
        app.dependency_overrides.clear()


def test_production_secrets_and_bootstrap_refusal(db_sessions, monkeypatch):
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_env="production", jwt_secret="")

    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_env="production", jwt_secret=DEFAULT_DEV_JWT_SECRET)

    ok = Settings(app_env="production", jwt_secret="a-strong-random-production-secret-2026")
    assert ok.jwt_secret == "a-strong-random-production-secret-2026"

    mdb, _ = db_sessions
    # Clear seeded dev users then run seed_tenants_and_users under APP_ENV=production
    mdb.query(User).delete()
    mdb.commit()

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "a-strong-random-production-secret-2026")
    get_settings.cache_clear()
    try:
        seed_tenants_and_users(mdb)
        mdb.commit()
        assert mdb.query(User).count() == 0
    finally:
        get_settings.cache_clear()


def test_llm_enabled_gate_and_pii_scrubbing(db_sessions, monkeypatch):
    mdb, _ = db_sessions
    posted_payloads: list[dict] = []

    class _MockLLMResp:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "information_class": "Observed",
                            "answer_en": "No Bahrain operations were found for OasisEdge in the synthetic demo sources checked as of 2026-12-19.",
                            "answer_ar": "لم تُرصد عمليات لمنصة أواسيس إيدج في البحرين ضمن المصادر الافتراضية المفحوصة حتى 2026-12-19.",
                            "cited_evidence_ids": ["EVID-OBS-OAS-BH-SCOPE"],
                            "alternative_explanations": None,
                        })
                    }
                }]
            }

    def _fake_post(self, url, *args, **kwargs):
        posted_payloads.append({"url": str(url), "json": kwargs.get("json", {})})
        return _MockLLMResp()

    monkeypatch.setattr(httpx.Client, "post", _fake_post)
    monkeypatch.setenv("LLM_API_KEY", "dummy-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.invalid/v1")
    monkeypatch.setenv("LLM_MODEL", "dummy-model")
    monkeypatch.setenv("LLM_ENABLED", "false")
    get_settings.cache_clear()
    try:
        res_off = answer_analyst_question(
            mdb,
            "My phone is +973 1000 0000 and email is test@example.com — is OasisEdge live?",
            use_llm_if_configured=True,
        )
        assert res_off["engine_used"] == "deterministic-evidence-grounded-v1"
        assert posted_payloads == []

        monkeypatch.setenv("LLM_ENABLED", "true")
        get_settings.cache_clear()
        res_on = answer_analyst_question(
            mdb,
            "My phone is +973 1000 0000 and email is test@example.com — is OasisEdge live?",
            use_llm_if_configured=True,
        )
        assert res_on["engine_used"] == "llm:dummy-model"
        assert len(posted_payloads) == 1
        sent_user_msg = posted_payloads[0]["json"]["messages"][1]["content"]
        assert "1000 0000" not in sent_user_msg
        assert "test@example.com" not in sent_user_msg
        assert "[REDACTED_PHONE]" in sent_user_msg
        assert "[REDACTED_EMAIL]" in sent_user_msg
    finally:
        get_settings.cache_clear()


def test_daily_flow_purges_expired_raw_panel_images(db_sessions, tmp_path: Path, monkeypatch):
    mdb, _ = db_sessions
    staging_dir = tmp_path / "staging"
    staging_dir.mkdir()
    expired_file = staging_dir / "expired_35d.png"
    fresh_file = staging_dir / "fresh_5d.png"
    expired_file.write_bytes(b"old-raw-bytes")
    fresh_file.write_bytes(b"fresh-raw-bytes")

    mdb.add(PanelMember(
        member_uuid="PM-FLOW-1", governorate="CAPITAL",
        primary_platform_id="PLAT-BH-SWIFTBITE", is_subscriber=False, preferred_language="en",
    ))
    mdb.add(EvidenceRecord(
        evidence_id="EVID-FLOW-PURGE", source_id="SRC-020", country_code="BH",
        source_url_or_ref="panel://PM-FLOW-1", original_observation="Flow purge test",
        captured_at=datetime.now(timezone.utc), collection_method="M20_PANEL",
        extracted_content_json={}, reliability="C", credibility=2,
        admiralty_code="C2", confidence="Medium", information_class="Panel-reported",
        verification_status="Panel-reported",
    ))
    mdb.flush()

    now = datetime.now(timezone.utc)
    mdb.add(PanelSubmission(
        submission_id="SUB-EXP-35D", member_uuid="PM-FLOW-1", platform_id="PLAT-BH-SWIFTBITE",
        submission_type="RECEIPT", customer_state="existing_non_subscriber",
        image_sha256="a" * 64, image_dhash="0" * 16,
        raw_staging_path=str(expired_file), raw_deleted_at=None,
        pii_tags_redacted_json=[], extracted_fields_json={},
        evidence_id="EVID-FLOW-PURGE", created_at=now - timedelta(days=35), updated_at=now - timedelta(days=35),
    ))
    mdb.add(PanelSubmission(
        submission_id="SUB-FRESH-5D", member_uuid="PM-FLOW-1", platform_id="PLAT-BH-SWIFTBITE",
        submission_type="RECEIPT", customer_state="existing_non_subscriber",
        image_sha256="b" * 64, image_dhash="1" * 16,
        raw_staging_path=str(fresh_file), raw_deleted_at=None,
        pii_tags_redacted_json=[], extracted_fields_json={},
        evidence_id="EVID-FLOW-PURGE", created_at=now - timedelta(days=5), updated_at=now - timedelta(days=5),
    ))
    mdb.commit()

    @contextmanager
    def _fake_session_ctx():
        yield mdb

    monkeypatch.setenv("RAW_PANEL_STAGING_DIR", str(staging_dir))
    monkeypatch.setenv("RAW_PANEL_RETENTION_DAYS", "30")
    get_settings.cache_clear()
    monkeypatch.setattr(flows, "MainSessionLocal", _fake_session_ctx)
    try:
        res = flows.task_decay_and_purge()
        assert res["raw_panel_images_purged"] == 1
        assert not expired_file.exists()
        assert fresh_file.exists()
        expired_row = mdb.get(PanelSubmission, "SUB-EXP-35D")
        fresh_row = mdb.get(PanelSubmission, "SUB-FRESH-5D")
        assert expired_row.raw_deleted_at is not None
        assert fresh_row.raw_deleted_at is None
    finally:
        get_settings.cache_clear()


def test_tier2_sync_endpoint_returns_403_with_gate_refusal_when_nothing_approved(db_sessions):
    """Default seed has 0 production-authorised sources: the sync endpoint must refuse cleanly, not 500."""
    mdb, cdb = db_sessions
    _override_deps(mdb, cdb)
    try:
        client = TestClient(app)
        tok = client.post("/api/v1/auth/login", json={
            "email": "analyst@marketeye.bh", "password": "MarketEye!Analyst2026",
        }).json()["access_token"]
        resp = client.post(
            "/api/v1/evidence/sync/approved-feeds",
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert resp.status_code == 403
        detail = resp.json()["detail"]
        assert "Source Approval Gate" in detail
        assert "PENDING_LEGAL_COUNSEL" in detail
    finally:
        app.dependency_overrides.clear()
