"""Unit tests for Arabic normalization, BHD basket arithmetic, Admiralty, Change Detection & M14 gates."""

from datetime import date, datetime, timezone
from decimal import Decimal
import pytest

from app.core.enums import ConfidenceLabel, InformationClass, RunStatus
from app.engines.admiralty import calculate_confidence, compute_decay_deadline, propagate_confidence
from app.engines.arabic_norm import normalize_arabic, normalize_bilingual
from app.engines.basket_index import compute_basket_totals, compute_relative_basket_index
from app.engines.change_detection import detect_field_changes
from app.engines.order_estimation import evaluate_order_estimate_eligibility
from app.pipelines.flows import resolve_active_slot_regime


def test_arabic_normalization_preserves_equivalence():
    assert normalize_arabic("مَطْعَمُ الهِلالِ — فرع السّيف ٩", strip_stopwords=True) == "الهلال السيف 9"
    assert normalize_arabic("هاربور برغر", strip_stopwords=False) == normalize_arabic("هاربور برجر", strip_stopwords=False)
    assert normalize_bilingual("روست هاوس كوفي") == normalize_bilingual("روست هاوس كافيه")


def test_basket_totals_and_bayexpress_net_payable():
    res = compute_basket_totals(
        item_subtotal="3.600",
        item_discounts="0.500",
        delivery_fee="0.700",
        service_fee="0.100",
        small_order_fee="0.000",
        cashback_earned_bhd="0.195",
    )
    assert res["total_payable"] == Decimal("3.900")
    assert res["effective_net_payable"] == Decimal("3.705")


def test_relative_basket_index_forbids_state_pooling():
    mixed_obs = [
        {"platform_id": "PLAT-BH-SWIFTBITE", "customer_state": "subscriber", "total_payable": "4.000", "is_available": True, "collection_status": "OBSERVED_OK"},
        {"platform_id": "PLAT-BH-PEARLDROP", "customer_state": "new_user", "total_payable": "2.500", "is_available": True, "collection_status": "OBSERVED_OK"},
    ]
    with pytest.raises(ValueError, match="cannot be pooled"):
        compute_relative_basket_index(mixed_obs)


def test_relative_basket_index_computation():
    obs = [
        {"platform_id": "PLAT-BH-SWIFTBITE", "customer_state": "existing_non_subscriber", "total_payable": "4.750", "is_available": True, "collection_status": "OBSERVED_OK"},
        {"platform_id": "PLAT-BH-DUNEDASH", "customer_state": "existing_non_subscriber", "total_payable": "4.300", "is_available": True, "collection_status": "OBSERVED_OK"},
        {"platform_id": "PLAT-BH-PEARLDROP", "customer_state": "existing_non_subscriber", "total_payable": "3.100", "is_available": True, "collection_status": "OBSERVED_OK"},
        {"platform_id": "PLAT-BH-BAYEXPRESS", "customer_state": "existing_non_subscriber", "total_payable": "4.300", "effective_net_payable": "4.085", "is_available": True, "collection_status": "OBSERVED_OK"},
    ]
    res = compute_relative_basket_index(obs)
    assert res["status"] == "Available"
    assert res["median_payable_bhd"] == "4.300"
    by_plat = {r["platform_id"]: r for r in res["indices"]}
    assert by_plat["PLAT-BH-SWIFTBITE"]["relative_index"] == 1.105
    assert by_plat["PLAT-BH-DUNEDASH"]["relative_index"] == 1.0
    assert by_plat["PLAT-BH-PEARLDROP"]["relative_index"] == 0.721


def test_admiralty_syndication_deduplication_and_decay():
    # Five copies of the SAME press release (same syndication_group_id) = ONE B2 source -> Medium, not High!
    syndicated = [
        {"reliability": "B", "credibility": 2, "syndication_group_id": "PR-2026-01"}
        for _ in range(5)
    ]
    assert calculate_confidence(InformationClass.OBSERVED, syndicated) == ConfidenceLabel.MEDIUM

    # Two independent A/B sources -> High
    independent = [
        {"reliability": "A", "credibility": 1, "syndication_group_id": "PR-A"},
        {"reliability": "B", "credibility": 2, "syndication_group_id": "PR-B"},
    ]
    assert calculate_confidence(InformationClass.OBSERVED, independent) == ConfidenceLabel.HIGH

    # Propagation takes lowest input confidence
    assert propagate_confidence(["High", "Medium", "Low"]) == ConfidenceLabel.LOW

    ts = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
    assert (compute_decay_deadline("price", ts) - ts).days == 7
    assert (compute_decay_deadline("ownership", ts) - ts).days == 365


def test_change_detection_failure_never_becomes_no_change():
    res = detect_field_changes(
        {"delivery_fee": "0.500"},
        {},
        run_status=RunStatus.ACCESS_DENIED.value,
    )
    assert res["effective_run_status"] == RunStatus.ACCESS_DENIED.value
    assert res["changes"] == []
    assert "prior state preserved" in res["pipeline_alert"]


def test_ramadan_1448_slot_regime(db_sessions):
    mdb, _ = db_sessions
    assert resolve_active_slot_regime(mdb, date(2027, 2, 8)) == "RAMADAN"
    assert resolve_active_slot_regime(mdb, date(2027, 3, 8)) == "RAMADAN"
    assert resolve_active_slot_regime(mdb, date(2027, 3, 9)) == "STANDARD"


def test_order_estimation_gate_rejects_unvalidated_sample():
    res = evaluate_order_estimate_eligibility(
        total_merchants=12,
        categories_covered=2,
        min_weeks_per_merchant=6,
        merchants_in_target_category=4,
        heldout_80ci_coverage=0.72,
    )
    assert res["eligible"] is False
    assert res["information_class"] == InformationClass.UNAVAILABLE.value
    assert "Insufficient evidence" in res["message"]
