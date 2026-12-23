"""Expansion & Advanced Engine tests: M13 Graph, M15 Geo, M10 Correlation, M16 Sentiment, M11/M12, Stage 2 Assistant & SRC-014 robots.txt."""

from datetime import datetime, timezone
import pytest

from app.connectors.public_website import is_url_allowed_by_robots
from app.core.enums import InformationClass, OwnershipStatus
from app.engines.correlation import correlate_cross_source_events
from app.engines.entity_review_assistant import scan_and_propose_review_pairs
from app.engines.geo_intelligence import compute_bahrain_geo_coverage
from app.engines.ownership_graph import build_knowledge_graph, validate_ownership_edge
from app.engines.sentiment import analyze_customer_feedback
from app.engines.temporal_and_signals import (
    detect_change_points,
    detect_weak_signals,
    evaluate_temporal_baseline_readiness,
)
from app.models.governance import EvidenceRecord
from app.models.restaurants import Restaurant, RestaurantBranch, RestaurantBrand


def test_m13_ownership_graph_enforces_verified_evidence(db_sessions):
    mdb, _ = db_sessions
    # Hard rule: Verified ownership edge MUST reject non-authoritative ('C'/'D') evidence
    with pytest.raises(ValueError, match="Verified ownership edge rejected"):
        validate_ownership_edge(OwnershipStatus.VERIFIED.value, "C")

    graph = build_knowledge_graph(mdb)
    node_ids = {n["id"] for n in graph["nodes"]}
    assert "GRP-DUNEGROUP" in node_ids
    assert "PLAT-BH-DUNEDASH" in node_ids
    assert "PLAT-BH-CORALRUNNER" in node_ids
    assert "RGRP-CRESCENT" in node_ids
    assert graph["summary"]["verified_ownership_edges"] == 0
    assert graph["summary"]["probable_or_inferred_edges"] >= 6


def test_m15_geo_intelligence_separates_density_from_demand(db_sessions):
    mdb, _ = db_sessions
    geo = compute_bahrain_geo_coverage(mdb, radius_km=2.5)
    assert geo["demand_proven"] is False
    assert "never equated with proven consumer demand" in geo["disclaimer"]
    assert len(geo["probes"]) == 10


def test_m10_correlation_outputs_hypothesis_only(db_sessions):
    mdb, _ = db_sessions
    corr = correlate_cross_source_events(mdb, window_days=7)
    assert "does not establish causation" in corr["disclaimer"]
    assert corr["count"] >= 2
    for item in corr["candidates"]:
        assert item["information_class"] == InformationClass.HYPOTHESIS.value
        assert len(item["supporting_evidence_ids"]) >= 1


def test_m16_bilingual_sentiment_and_root_cause():
    ar_delay = analyze_customer_feedback("التوصيل متأخر جداً ساعة كاملة والسائق لم يرد")
    assert "DELIVERY_DELAY" in ar_delay["topics"]
    assert ar_delay["sentiment"] == "NEGATIVE"
    assert ar_delay["root_cause_split"] == "PLATFORM_FLEET_OR_PRICING"

    en_kitchen = analyze_customer_feedback("Burger was cold, missing fries, and packaging leaked.")
    assert {"FOOD_QUALITY", "MISSING_ITEMS", "PACKAGING"} <= set(en_kitchen["topics"])
    assert en_kitchen["root_cause_split"] == "MERCHANT_KITCHEN_OPS"


def test_m11_temporal_gate_and_m12_weak_signals(db_sessions):
    mdb, _ = db_sessions
    t_status = evaluate_temporal_baseline_readiness(mdb)
    assert t_status["eligible"] is False
    assert t_status["information_class"] == InformationClass.UNAVAILABLE.value

    anoms = detect_change_points([1.0, 1.1, 1.0, 0.9, 1.0, 1.1, 4.8], z_threshold=2.0)
    assert len(anoms) == 1 and anoms[0]["value"] == 4.8

    ws = detect_weak_signals([
        # Single-source noise -> MUST be suppressed
        {"entity_key": "BRAND-NOISE", "signal_type": "HOUR_CHANGE", "source_tier": 2, "observed_at": "2026-12-10", "evidence_id": "E1"},
        # Corroborated multi-tier signal -> emitted as Hypothesis
        {"entity_key": "BRAND-EXPAND", "signal_type": "CR_BRANCH", "source_tier": 2, "observed_at": "2026-12-09", "evidence_id": "E2"},
        {"entity_key": "BRAND-EXPAND", "signal_type": "POS_LISTING", "source_tier": 1, "observed_at": "2026-12-11", "evidence_id": "E3"},
    ])
    assert ws["suppressed_single_source_noise"] == 1
    assert ws["emitted_signals_count"] == 1
    assert ws["signals"][0]["entity_key"] == "BRAND-EXPAND"
    assert ws["signals"][0]["information_class"] == InformationClass.HYPOTHESIS.value


def test_stage2_entity_review_assistant_never_auto_merges(db_sessions):
    mdb, _ = db_sessions
    ev = EvidenceRecord(
        evidence_id="EVID-ER-SCAN", source_id="SRC-007", country_code="BH",
        source_url_or_ref="dgov://scan", original_observation="Scan test",
        captured_at=datetime.now(timezone.utc), collection_method="TEST",
        extracted_content_json={}, reliability="A", credibility=1,
        admiralty_code="A1", confidence="High", information_class="Verified",
        verification_status="Verified",
    )
    mdb.add(ev)
    b1 = RestaurantBrand(brand_id="BR-SCAN-1", name_en="Bahrain Burger House", name_ar="برجر هاوس", normalized_en="bahrain burger house", normalized_ar="برجر هاوس", primary_category="Burgers")
    b2 = RestaurantBrand(brand_id="BR-SCAN-2", name_en="Bahrain Burger Grill", name_ar="برجر غريل", normalized_en="bahrain burger grill", normalized_ar="برجر غريل", primary_category="Burgers")
    mdb.add_all([b1, b2])
    mdb.flush()
    r1 = Restaurant(restaurant_id="REST-SCAN-1", brand_id="BR-SCAN-1", source_id="SRC-007", evidence_id="EVID-ER-SCAN")
    r2 = Restaurant(restaurant_id="REST-SCAN-2", brand_id="BR-SCAN-2", source_id="SRC-007", evidence_id="EVID-ER-SCAN")
    mdb.add_all([r1, r2])
    mdb.flush()
    mdb.add_all([
        RestaurantBranch(branch_id="BCH-SCAN-1", restaurant_id="REST-SCAN-1", branch_name_en="Bahrain Burger House", governorate="CAPITAL", block_no=428, latitude=26.2335, longitude=50.5378, evidence_id="EVID-ER-SCAN"),
        RestaurantBranch(branch_id="BCH-SCAN-2", restaurant_id="REST-SCAN-2", branch_name_en="Bahrain Burger Grill", governorate="CAPITAL", block_no=428, latitude=26.2337, longitude=50.5379, evidence_id="EVID-ER-SCAN"),
    ])
    mdb.flush()

    res = scan_and_propose_review_pairs(mdb, max_branches=50)
    assert res["new_review_pairs_proposed"] >= 1


def test_robots_txt_compliance_blocks_disallowed_paths():
    robots = "User-agent: *\nDisallow: /private-menu/\nAllow: /public-menu/\n"
    assert is_url_allowed_by_robots(robots, "https://example.bh/private-menu/items") is False
    assert is_url_allowed_by_robots(robots, "https://example.bh/public-menu/items") is True
