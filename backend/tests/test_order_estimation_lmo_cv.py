"""M14 Order Estimation Leave-Merchant-Out Cross-Validation (LMO-CV) tests."""

import math
import random

from app.core.enums import InformationClass
from app.engines.order_estimation import fit_and_validate_hierarchical_estimator


def _generate_synthetic_bahrain_cohort(n_per_cat: int, weeks: int) -> list[dict]:
    rng = random.Random(42)
    cats = {
        "Burgers": 180.0,
        "Coffee": 140.0,
        "Arabic": 160.0,
        "Asian": 115.0,
    }
    rows = []
    for cat, base in cats.items():
        for i in range(n_per_cat):
            branches = 1 if i % 3 != 0 else 2
            # Realistic log-normal variation across Bahrain restaurants
            merchant_rate = base * math.exp(rng.gauss(0.0, 0.25))
            hist = [max(10.0, merchant_rate * branches + rng.gauss(0.0, 12.0)) for _ in range(weeks)]
            rows.append({
                "merchant_id": f"{cat}-{i}",
                "category": cat,
                "branch_count": branches,
                "weekly_orders_history": hist,
            })
    return rows


def test_m14_lmo_cv_passes_calibrated_48_merchant_cohort():
    cohort = _generate_synthetic_bahrain_cohort(n_per_cat=12, weeks=14)  # 48 merchants x 4 cats x 14 wks
    res = fit_and_validate_hierarchical_estimator(cohort, target_category="Burgers", top_down_aligned=True)
    assert res["eligible"] is True
    assert res["information_class"] == InformationClass.ESTIMATED.value
    assert 0.75 <= res["lmo_80ci_coverage"] <= 0.85
    assert res["per_branch_weekly_range"][0] < res["per_branch_weekly_range"][1]


def test_m14_lmo_cv_blocks_insufficient_merchant_sample():
    small_cohort = _generate_synthetic_bahrain_cohort(n_per_cat=4, weeks=14)  # 16 merchants < 40!
    res = fit_and_validate_hierarchical_estimator(small_cohort, target_category="Burgers")
    assert res["eligible"] is False
    assert res["information_class"] == InformationClass.UNAVAILABLE.value
    assert "Insufficient evidence" in res["message"]
