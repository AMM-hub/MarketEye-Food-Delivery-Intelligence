"""Production-readiness tests: 1,400-record Gold Suite, AI Q&A, Tier-2 feeds, Hash-Chain, PDPL Incidents & Backups."""

import hashlib
from pathlib import Path
import subprocess

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.connectors.tier2_approved_feeds import (
    CorporateDisclosureFeedConnector,
    FoursquarePlacesConnector,
    OfficialAnnouncementsConnector,
    OfficialGazetteConnector,
    OverturePlacesConnector,
)
from app.core.database import get_custodian_db, get_db
from app.core.enums import InformationClass, SARStatus
from app.core.security import verify_audit_log_chain, write_audit_log
from app.engines.gold_eval import run_all_gold_evaluations
from app.main import app
from app.models import Base, CustodianBase
from app.models.governance import AuditLog, SourceApprovalRecord
from scripts.backup_and_restore import create_atomic_backup, verify_backup_restore


def test_exact_directive_scale_1400_gold_benchmarks(db_sessions):
    mdb, _ = db_sessions
    res = run_all_gold_evaluations(mdb)
    assert res["all_benchmarks_passed"] is True
    assert res["total_gold_records"] == 1400
    ds = res["datasets"]
    assert ds["entity_pairs"]["count"] == 500
    assert ds["entity_pairs"]["auto_merge_fp"] == 0
    assert ds["entity_pairs"]["precision"] >= 0.98
    assert ds["product_matches"]["count"] == 300
    assert ds["product_matches"]["auto_match_fp"] == 0
    assert ds["product_matches"]["precision"] >= 0.95
    assert ds["promo_classes"]["count"] == 400
    assert ds["promo_classes"]["macro_f1"] >= 0.85
    assert ds["promo_classes"]["funding_mismatches"] == 0
    assert ds["ownership_links"]["count"] == 100
    assert ds["ownership_links"]["false_verified_allowed"] == 0
    assert ds["analyst_qa"]["count"] == 100
    assert ds["analyst_qa"]["unsupported_claims"] == 0
    assert ds["analyst_qa"]["citation_accuracy"] == 1.0
    assert ds["analyst_qa"]["information_class_accuracy"] >= 0.98


def test_approved_tier2_connectors_and_change_detection(db_sessions):
    mdb, _ = db_sessions
    # Test-only SAR promotion in isolated temp DB to exercise connector parsing
    for sar in mdb.execute(
        select(SourceApprovalRecord).where(
            SourceApprovalRecord.source_id.in_(("SRC-009", "SRC-010", "SRC-012", "SRC-013", "SRC-019"))
        )
    ).scalars().all():
        sar.status = SARStatus.APPROVED_FOR_PROD.value
    mdb.commit()

    # SRC-009 Foursquare Places with Bahrain bbox filter (filters out Riyadh coords)
    r_fsq = FoursquarePlacesConnector().run(
        mdb,
        records=[
            {"fsq_place_id": "FSQ-1", "name": "Seef Burger", "name_ar": "سيف برجر", "latitude": 26.2335, "longitude": 50.5378},
            {"fsq_place_id": "FSQ-OUT", "name": "Riyadh Place", "latitude": 24.7136, "longitude": 46.6753},
        ],
    )
    assert r_fsq.records_ingested == 1

    # SRC-010 Overture Maps Places + second snapshot detecting category change
    r_ovt1 = OverturePlacesConnector().run(
        mdb,
        records=[{"id": "OVT-1", "name": "CloudFork Adliya", "category": "Cloud Kitchen", "latitude": 26.2165, "longitude": 50.5831}],
    )
    assert r_ovt1.records_ingested == 1
    r_ovt2 = OverturePlacesConnector().run(
        mdb,
        records=[{"id": "OVT-1", "name": "CloudFork Adliya", "category": "Dark Kitchen Hub", "latitude": 26.2165, "longitude": 50.5831}],
    )
    assert r_ovt2.changes_detected >= 1

    # SRC-012 Exchange Corporate Disclosures + SRC-013 Announcements + SRC-019 Gazettes
    r_disc = CorporateDisclosureFeedConnector().run(mdb)
    assert r_disc.records_ingested >= 5
    r_ann = OfficialAnnouncementsConnector().run(
        mdb,
        announcements=[{"entity_key": "ANN-1", "title": "PearlDrop BH", "syndication_group_id": "SYN-01"}],
    )
    assert r_ann.records_ingested == 1
    r_gaz = OfficialGazetteConnector().run(
        mdb,
        notices=[{"entity_key": "GAZ-1", "instrument": "Demo Regulation 109"}],
    )
    assert r_gaz.records_ingested == 1
    mdb.commit()


def test_audit_log_hash_chain_verification_and_tamper_detection(db_sessions):
    mdb, _ = db_sessions
    write_audit_log(mdb, "admin-1", "LOGIN", "User", "u1", {"ok": True})
    write_audit_log(mdb, "analyst-1", "REVIEW", "EntityReviewPair", "p1", {"decision": "REJECTED"})
    mdb.commit()

    ok_res = verify_audit_log_chain(mdb)
    assert ok_res["chain_valid"] is True
    assert ok_res["entries_verified"] >= 2

    # Tampers row payload without rehashing -> verifier MUST catch exact seq_no
    first_row = mdb.query(AuditLog).order_by(AuditLog.seq_no).first()
    assert first_row is not None
    first_row.payload_json = {"ok": False, "tampered": True}
    mdb.commit()

    bad_res = verify_audit_log_chain(mdb)
    assert bad_res["chain_valid"] is False
    assert first_row.seq_no in bad_res["broken_seq_nos"]


def test_ai_qa_incidents_and_tier2_api_endpoints(db_sessions):
    mdb, cdb = db_sessions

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

        qa = client.post("/api/v1/intelligence/qa", headers=auth_headers, json={
            "question": "Is OasisEdge live in Bahrain as of December 2026?",
            "use_llm_if_configured": False,
        })
        assert qa.status_code == 200
        qaj = qa.json()
        assert qaj["information_class"] == InformationClass.OBSERVED.value
        assert "NOT_LIVE_IN_BAHRAIN" in qaj["answer_en"]
        assert len(qaj["cited_evidence_ids"]) >= 1
        assert qaj["unsupported_claims_count"] == 0

        inc = client.post("/api/v1/governance/incidents", headers=auth_headers, json={
            "title": "Suspected unauthorized token check",
            "severity": "HIGH",
            "incident_type": "PDPL_DATA_BREACH",
            "owner_name": "Bahrain DPO",
            "personal_data_affected": True,
            "summary": "Triggering mandatory 72-hour Bahrain PDPA notification clock.",
        })
        assert inc.status_code == 200
        assert inc.json()["pdpa_72h_deadline_utc"] is not None

        inc_list = client.get("/api/v1/governance/incidents")
        assert inc_list.status_code == 200
        assert len(inc_list.json()) >= 1

        chain = client.get("/api/v1/governance/audit-logs/verify")
        assert chain.status_code == 200
        assert chain.json()["chain_valid"] is True

        # Test-only SAR promotion in isolated temp DB to exercise Tier-2 feed sync endpoint
        for sar in mdb.execute(
            select(SourceApprovalRecord).where(
                SourceApprovalRecord.source_id.in_(("SRC-012", "SRC-013", "SRC-019"))
            )
        ).scalars().all():
            sar.status = SARStatus.APPROVED_FOR_PROD.value
        mdb.commit()

        feeds = client.post("/api/v1/evidence/sync/approved-feeds", headers=auth_headers)
        assert feeds.status_code == 200
        assert feeds.json()["executed_count"] == 3

        # Insert a late-alphabet restaurant and verify filter-before-limit + pagination work cleanly
        from app.models.restaurants import Restaurant, RestaurantBranch, RestaurantBrand
        for idx in range(55):
            bid = f"BRD-PAG-{idx:03d}"
            rid = f"RST-PAG-{idx:03d}"
            brid = f"BRN-PAG-{idx:03d}"
            name = "Zzz Target Grill" if idx == 54 else f"Aaa Mock Outlet {idx:03d}"
            mdb.add(RestaurantBrand(
                brand_id=bid, name_en=name, name_ar=f"مطعم {idx}",
                normalized_en=name.lower(), normalized_ar=f"مطعم {idx}", primary_category="Grill",
            ))
            mdb.add(Restaurant(
                restaurant_id=rid,
                brand_id=bid,
                source_id="SRC-007",
                evidence_id="EVID-VER-DND-CRL-ACQ",
            ))
            mdb.add(RestaurantBranch(
                branch_id=brid, restaurant_id=rid, branch_name_en=name, branch_name_ar=f"مطعم {idx}",
                governorate="NORTHERN" if idx == 54 else "CAPITAL", block_no=525 if idx == 54 else 338,
                latitude=26.19, longitude=50.48, evidence_id="EVID-VER-DND-CRL-ACQ",
            ))
        mdb.commit()

        pg = client.get("/api/v1/coverage/restaurants?paginated=true&limit=10&offset=0").json()
        assert pg["total"] >= 55
        assert len(pg["items"]) == 10
        assert "CAPITAL" in pg["facets"]["governorates"]
        assert "Grill" in pg["facets"]["categories"]

        found = client.get("/api/v1/coverage/restaurants?paginated=true&q=Target&limit=10").json()
        assert found["total"] == 1
        assert found["items"][0]["name_en"] == "Zzz Target Grill"
        assert found["items"][0]["governorate"] == "NORTHERN"
    finally:
        app.dependency_overrides.clear()


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def test_atomic_backup_and_isolated_restore_verification(tmp_path: Path):
    main_db = tmp_path / "seed_main.db"
    cust_db = tmp_path / "seed_custodian.db"
    main_url = f"sqlite:///{main_db}"
    cust_url = f"sqlite:///{cust_db}"

    m_engine = create_engine(main_url, connect_args={"check_same_thread": False})
    c_engine = create_engine(cust_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=m_engine)
    CustodianBase.metadata.create_all(bind=c_engine)

    MainSess = sessionmaker(bind=m_engine, autocommit=False, autoflush=False, expire_on_commit=False)
    with MainSess() as mdb:
        write_audit_log(mdb, "admin-1", "BACKUP_SEED", "Tenant", "t-1", {"ok": True})
        write_audit_log(mdb, "analyst-1", "REVIEW", "EntityReviewPair", "p-1", {"decision": "VERIFIED"})
        mdb.commit()
    m_engine.dispose()
    c_engine.dispose()

    main_sha_before = _file_sha256(main_db)
    cust_sha_before = _file_sha256(cust_db)

    backup_dir = tmp_path / "backups"
    manifest = create_atomic_backup(
        out_dir=backup_dir,
        main_url=main_url,
        custodian_url=cust_url,
    )
    assert "main" in manifest["artifacts"]
    assert "custodian" in manifest["artifacts"]

    ver = verify_backup_restore(manifest)
    assert ver["restore_verified"] is True
    assert ver["details"]["main"]["integrity_check"] == "ok"
    assert ver["details"]["custodian"]["integrity_check"] == "ok"
    assert ver["details"]["main"]["audit_chain"]["chain_valid"] is True
    assert ver["details"]["main"]["audit_chain"]["entries_verified"] == 2
    assert _file_sha256(main_db) == main_sha_before
    assert _file_sha256(cust_db) == cust_sha_before


def test_backup_fails_loudly_on_missing_database(tmp_path: Path):
    missing_main_url = f"sqlite:///{tmp_path / 'missing_main.db'}"
    cust_db = tmp_path / "existing_custodian.db"
    c_engine = create_engine(f"sqlite:///{cust_db}", connect_args={"check_same_thread": False})
    CustodianBase.metadata.create_all(bind=c_engine)
    c_engine.dispose()

    with pytest.raises(FileNotFoundError, match="main"):
        create_atomic_backup(
            out_dir=tmp_path / "backups",
            main_url=missing_main_url,
            custodian_url=f"sqlite:///{cust_db}",
        )

    with pytest.raises(ValueError):
        verify_backup_restore({"created_at_utc": "20261220T000000Z", "artifacts": {}})


def test_backup_fails_loudly_on_pg_dump_failure(tmp_path: Path, monkeypatch):
    def _fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args=args[0], returncode=2, stdout="", stderr="pg_dump: connection refused")

    monkeypatch.setattr(subprocess, "run", _fake_run)
    with pytest.raises(RuntimeError, match="pg_dump"):
        create_atomic_backup(
            out_dir=tmp_path / "backups",
            main_url="postgresql://user:secret@localhost:5432/market_eye",
            custodian_url="postgresql://user:secret@localhost:5432/custodian",
        )


def test_showcase_demo_seed_populates_rich_labelled_views(db_sessions):
    from sqlalchemy import func
    from app.models.custodian import MerchantAggregate
    from app.models.measurement import BasketObservation
    from app.models.restaurants import RestaurantBranch
    from app.seed.bootstrap import seed_showcase_demo_data

    mdb, cdb = db_sessions
    first = seed_showcase_demo_data(mdb, cdb)
    mdb.commit()
    cdb.commit()
    assert first["demo_branches"] >= 20
    assert first["demo_basket_observations_added"] > 0
    assert first["custodian_cells_released"] == 2

    # Idempotent re-run must not duplicate branches, observations, or custodian aggregates
    branches_count = mdb.execute(select(func.count()).select_from(RestaurantBranch)).scalar_one()
    obs_count = mdb.execute(select(func.count()).select_from(BasketObservation)).scalar_one()
    aggs_count = mdb.execute(select(func.count()).select_from(MerchantAggregate)).scalar_one()
    govs = set(mdb.execute(select(RestaurantBranch.governorate)).scalars().all())
    assert govs == {"CAPITAL", "MUHARRAQ", "NORTHERN", "SOUTHERN"}
    assert branches_count >= 24

    second = seed_showcase_demo_data(mdb, cdb)
    mdb.commit()
    cdb.commit()
    assert second["demo_basket_observations_added"] == 0
    assert mdb.execute(select(func.count()).select_from(RestaurantBranch)).scalar_one() == branches_count
    assert mdb.execute(select(func.count()).select_from(BasketObservation)).scalar_one() == obs_count
    assert mdb.execute(select(func.count()).select_from(MerchantAggregate)).scalar_one() == aggs_count

    # Zero APPROVED_FOR_PROD SARs even after showcase seed
    assert mdb.execute(
        select(func.count()).select_from(SourceApprovalRecord).where(
            SourceApprovalRecord.status == SARStatus.APPROVED_FOR_PROD.value
        )
    ).scalar_one() == 0

    # Custodian aggregates expose coarse bands only, zero legacy exact columns
    for agg in mdb.execute(select(MerchantAggregate)).scalars().all():
        assert agg.distribution_released is True
        assert agg.median_weekly_orders is None
        assert agg.p25_weekly_orders is None
        assert agg.p75_weekly_orders is None
        assert agg.avg_net_payout_ratio is None
        assert agg.median_weekly_orders_band is not None

    # Live default GET /baskets/index (include_sandbox=False) still returns Unavailable!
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
        live_res = client.get("/api/v1/baskets/index?probe_id=PRB-BH-02&slot_id=SLOT-WD-DINNER&basket_id=BSK-SR-BURGER-1&customer_state=existing_non_subscriber")
        assert live_res.status_code == 200
        assert live_res.json()["status"] == "Unavailable"

        demo_res = client.get("/api/v1/baskets/index?probe_id=PRB-BH-02&slot_id=SLOT-WD-DINNER&basket_id=BSK-SR-BURGER-1&customer_state=existing_non_subscriber&include_sandbox=true")
        assert demo_res.status_code == 200
        assert demo_res.json()["status"] == "Available"
        assert len(demo_res.json()["indices"]) == 4
    finally:
        app.dependency_overrides.clear()
