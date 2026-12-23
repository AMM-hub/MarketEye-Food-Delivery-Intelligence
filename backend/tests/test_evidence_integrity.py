"""WP1 Evidence Integrity acceptance tests: CR verification, non-homepage A1 evidence, ORM guards & idempotency."""

from datetime import datetime, timezone
import re

import pytest
from sqlalchemy import func, select

from app.core.enums import InformationClass, OwnershipStatus
from app.models.governance import EvidenceRecord
from app.models.restaurants import (
    Company,
    OwnershipRelationship,
    RestaurantBrand,
    RestaurantGroup,
)
from app.seed.bootstrap import seed_bahrain_groups_and_ownership

_PLACEHOLDER_RE = re.compile(r"(PENDING|PLACEHOLDER|TBD)", re.IGNORECASE)
_VERIFIED_WORD_RE = re.compile(r"\bverified\b", re.IGNORECASE)


def _local_is_placeholder_cr(cr_no: str | None) -> bool:
    if cr_no is None or not str(cr_no).strip():
        return True
    return bool(_PLACEHOLDER_RE.search(str(cr_no)))


def _local_is_bare_homepage(url: str | None) -> bool:
    from urllib.parse import urlparse

    if not url or not str(url).strip():
        return True
    parsed = urlparse(str(url).strip())
    return parsed.path.strip("/") == "" and not parsed.query and not parsed.fragment


def test_seeded_companies_with_placeholder_cr_never_marked_verified(db_sessions):
    mdb, _ = db_sessions
    companies = mdb.execute(select(Company)).scalars().all()
    assert len(companies) >= 5

    for company in companies:
        if _local_is_placeholder_cr(company.sijilat_cr_no):
            assert not _VERIFIED_WORD_RE.search(company.cr_status), (
                f"{company.company_id} has placeholder CR '{company.sijilat_cr_no}' with cr_status='{company.cr_status}'"
            )
            assert "Verified" not in company.cr_status, (
                f"{company.company_id} has capital 'Verified' in cr_status='{company.cr_status}'"
            )


def test_seeded_verified_ownership_edges_require_authoritative_non_homepage_evidence(db_sessions):
    mdb, _ = db_sessions
    rels = mdb.execute(select(OwnershipRelationship)).scalars().all()
    assert len(rels) >= 6

    ev_by_id = {
        e.evidence_id: e for e in mdb.execute(select(EvidenceRecord)).scalars().all()
    }
    assert "EVID-VER-BH-GROUPS" not in ev_by_id

    for rel in rels:
        ev = ev_by_id.get(rel.evidence_id)
        assert ev is not None, f"{rel.rel_id} missing EvidenceRecord '{rel.evidence_id}'"
        if rel.verification_status == OwnershipStatus.VERIFIED.value:
            assert ev.reliability.upper() == "A"
            assert ev.verification_status == "Verified"
            assert ev.information_class == InformationClass.VERIFIED.value
            assert not _local_is_bare_homepage(ev.source_url_or_ref)
            assert isinstance(ev.extracted_content_json, dict)
            assert ev.extracted_content_json.get("supports_ownership_edge") is True


def test_ownership_helpers_and_bare_homepage_rejection(db_sessions):
    mdb, _ = db_sessions
    from app.engines.ownership_graph import (
        build_knowledge_graph,
        is_bare_homepage_url,
        is_placeholder_cr,
        upsert_ownership_relationship,
        validate_ownership_edge,
    )

    assert is_placeholder_cr(None) is True
    assert is_placeholder_cr("") is True
    assert is_placeholder_cr("BH-CR-pending-1") is True
    assert is_placeholder_cr("CR-placeholder-99") is True
    assert is_placeholder_cr("TBD-001") is True
    assert is_placeholder_cr("12345-1") is False

    assert is_bare_homepage_url("https://crescentgroup.demo.example") is True
    assert is_bare_homepage_url("https://example.com/") is True
    assert is_bare_homepage_url("https://registry.demo.example/cr/12345") is False
    assert is_bare_homepage_url("https://registry.demo.example/?cr=12345") is False

    # Bare homepage URL must be rejected even with reliability='A' and supports_ownership_edge=True
    bare_ev = EvidenceRecord(
        evidence_id="EVID-TEST-BARE-HOME",
        source_id="SRC-008",
        country_code="BH",
        source_url_or_ref="https://crescentgroup.demo.example",
        original_observation="Homepage URL",
        captured_at=datetime.now(timezone.utc),
        collection_method="TEST",
        extracted_content_json={"supports_ownership_edge": True},
        reliability="A",
        credibility=1,
        admiralty_code="A1",
        confidence="High",
        information_class=InformationClass.VERIFIED.value,
        verification_status="Verified",
    )
    mdb.add(bare_ev)
    mdb.flush()

    with pytest.raises(ValueError, match="Verified ownership edge rejected"):
        validate_ownership_edge(OwnershipStatus.VERIFIED.value, "A", evidence=bare_ev)

    with pytest.raises(ValueError, match="Verified ownership edge rejected"):
        upsert_ownership_relationship(
            mdb,
            rel_id="OREL-TEST-BARE-HOME",
            parent_type="Company",
            parent_id="COMP-CRESCENT",
            child_type="Brand",
            child_id="BRD-CRESCENTGRILL",
            relationship_type="OWNS",
            verification_status=OwnershipStatus.VERIFIED.value,
            confidence_score=0.99,
            evidence_id="EVID-TEST-BARE-HOME",
        )

    # Example.com/ bare homepage also rejected
    bare_ev_slash = EvidenceRecord(
        evidence_id="EVID-TEST-BARE-SLASH",
        source_id="SRC-008",
        country_code="BH",
        source_url_or_ref="https://example.com/",
        original_observation="Homepage slash URL",
        captured_at=datetime.now(timezone.utc),
        collection_method="TEST",
        extracted_content_json={"supports_ownership_edge": True},
        reliability="A",
        credibility=1,
        admiralty_code="A1",
        confidence="High",
        information_class=InformationClass.VERIFIED.value,
        verification_status="Verified",
    )
    mdb.add(bare_ev_slash)
    mdb.flush()

    with pytest.raises(ValueError, match="Verified ownership edge rejected"):
        validate_ownership_edge(OwnershipStatus.VERIFIED.value, "A", evidence=bare_ev_slash)

    # Valid specific CR filing URL with supports_ownership_edge=True passes
    valid_ev = EvidenceRecord(
        evidence_id="EVID-TEST-CR-VALID",
        source_id="SRC-008",
        country_code="BH",
        source_url_or_ref="https://registry.demo.example/CRDetails?cr=12345",
        original_observation="Official demo CR detail page",
        captured_at=datetime.now(timezone.utc),
        collection_method="TEST",
        extracted_content_json={"supports_ownership_edge": True, "cr_no": "12345"},
        reliability="A",
        credibility=1,
        admiralty_code="A1",
        confidence="High",
        information_class=InformationClass.VERIFIED.value,
        verification_status="Verified",
    )
    mdb.add(valid_ev)
    mdb.flush()
    validate_ownership_edge(OwnershipStatus.VERIFIED.value, "A", evidence=valid_ev)

    # Knowledge graph must never emit Verified for SUBSIDIARY_OF / HAS_BRAND on unverified companies
    graph = build_knowledge_graph(mdb)
    for link in graph["links"]:
        if link["label"] in ("SUBSIDIARY_OF", "HAS_BRAND"):
            assert link["verification_status"] != OwnershipStatus.VERIFIED.value


def test_direct_orm_writes_blocked_by_sqlalchemy_listeners(db_sessions):
    mdb, _ = db_sessions
    import app.engines.ownership_graph  # noqa: F401 - ensure listeners are registered

    # Direct Company insert with placeholder CR + Verified status must fail
    bad_company = Company(
        company_id="COMP-TEST-BAD",
        group_id="RGRP-CRESCENT",
        legal_name_en="Bad Test Co",
        legal_name_ar="",
        sijilat_cr_no="BH-CR-PENDING-999",
        cr_status="Verified Corporate",
    )
    mdb.add(bad_company)
    with pytest.raises(ValueError):
        mdb.flush()
    mdb.rollback()

    # Direct Company update setting Verified on placeholder CR must fail
    existing_comp = mdb.execute(
        select(Company).where(Company.company_id == "COMP-CRESCENT")
    ).scalar_one()
    existing_comp.cr_status = "Verified"
    with pytest.raises(ValueError):
        mdb.flush()
    mdb.rollback()

    # Direct OwnershipRelationship insert bypassing upsert_ownership_relationship must fail
    bad_ev = EvidenceRecord(
        evidence_id="EVID-TEST-DIRECT-HOMEPAGE",
        source_id="SRC-008",
        country_code="BH",
        source_url_or_ref="https://example.com/",
        original_observation="Bare homepage",
        captured_at=datetime.now(timezone.utc),
        collection_method="TEST",
        extracted_content_json={"supports_ownership_edge": True},
        reliability="A",
        credibility=1,
        admiralty_code="A1",
        confidence="High",
        information_class=InformationClass.VERIFIED.value,
        verification_status="Verified",
    )
    mdb.add(bad_ev)
    mdb.flush()

    bad_rel = OwnershipRelationship(
        rel_id="OREL-TEST-BYPASS",
        parent_type="Company",
        parent_id="COMP-CRESCENT",
        child_type="Brand",
        child_id="BRD-CRESCENTGRILL",
        relationship_type="OWNS",
        verification_status=OwnershipStatus.VERIFIED.value,
        confidence_score=0.99,
        evidence_id="EVID-TEST-DIRECT-HOMEPAGE",
    )
    mdb.add(bad_rel)
    with pytest.raises(ValueError):
        mdb.flush()
    mdb.rollback()

    # Direct OwnershipRelationship update upgrading Probable -> Verified without A-grade non-homepage evidence must fail
    existing_rel = mdb.execute(
        select(OwnershipRelationship).where(OwnershipRelationship.rel_id == "OREL-CRESCENT-1")
    ).scalar_one()
    existing_rel.verification_status = OwnershipStatus.VERIFIED.value
    with pytest.raises(ValueError):
        mdb.flush()
    mdb.rollback()


def test_seed_bahrain_groups_and_ownership_is_idempotent(db_sessions):
    mdb, _ = db_sessions

    before_groups = mdb.execute(select(func.count()).select_from(RestaurantGroup)).scalar_one()
    before_companies = mdb.execute(select(func.count()).select_from(Company)).scalar_one()
    before_brands = mdb.execute(select(func.count()).select_from(RestaurantBrand)).scalar_one()
    before_rels = mdb.execute(select(func.count()).select_from(OwnershipRelationship)).scalar_one()
    before_evs = mdb.execute(select(func.count()).select_from(EvidenceRecord)).scalar_one()

    seed_bahrain_groups_and_ownership(mdb)
    mdb.commit()

    assert mdb.execute(select(func.count()).select_from(RestaurantGroup)).scalar_one() == before_groups
    assert mdb.execute(select(func.count()).select_from(Company)).scalar_one() == before_companies
    assert mdb.execute(select(func.count()).select_from(RestaurantBrand)).scalar_one() == before_brands
    assert mdb.execute(select(func.count()).select_from(OwnershipRelationship)).scalar_one() == before_rels
    assert mdb.execute(select(func.count()).select_from(EvidenceRecord)).scalar_one() == before_evs


def test_per_group_observed_evidence_and_restaurant_profile_fallback(db_sessions):
    mdb, _ = db_sessions
    from app.api.v1.restaurants import get_restaurant_profile
    from app.models.restaurants import Restaurant

    expected_urls = {
        "EVID-OBS-GRP-CRESCENT": "https://crescentgroup.demo.example",
        "EVID-OBS-GRP-HARBOR": "https://harborburger.demo.example",
        "EVID-OBS-GRP-MARINA": "https://marinadining.demo.example",
        "EVID-OBS-GRP-PEARLQSR": "https://pearlqsr.demo.example",
        "EVID-OBS-GRP-CLOUDFORK": "https://cloudfork.demo.example",
    }
    for eid, url in expected_urls.items():
        ev = mdb.get(EvidenceRecord, eid)
        assert ev is not None, f"Missing {eid}"
        assert ev.reliability == "B"
        assert ev.credibility == 2
        assert ev.admiralty_code == "B2"
        assert ev.confidence == "Medium"
        assert ev.information_class == InformationClass.OBSERVED.value
        assert ev.verification_status == "Observed"
        assert ev.source_url_or_ref == url
        assert ev.extracted_content_json.get("supports_ownership_edge") is False

    for rel_id in ("OREL-HARBOR-1", "OREL-HARBOR-2", "OREL-CLOUDFORK-1", "OREL-CLOUDFORK-2"):
        rel = mdb.get(OwnershipRelationship, rel_id)
        assert rel is not None
        assert rel.verification_status == OwnershipStatus.PROBABLE.value
        assert rel.evidence_id != "EVID-OBS-GRP-CRESCENT"

    # Brand linked to COMP-MARINA has no OwnershipRelationship rows; API must NOT return Verified
    rest = Restaurant(
        restaurant_id="REST-MARINA-RH",
        brand_id="BRD-ROASTHOUSE",
        country_code="BH",
        is_cloud_kitchen_brand=False,
        source_id="SRC-014",
        evidence_id="EVID-OBS-GRP-MARINA",
    )
    mdb.add(rest)
    mdb.flush()

    profile = get_restaurant_profile("REST-MARINA-RH", db=mdb)
    assert profile["ownership"]["verification_status"] == OwnershipStatus.UNVERIFIED.value

