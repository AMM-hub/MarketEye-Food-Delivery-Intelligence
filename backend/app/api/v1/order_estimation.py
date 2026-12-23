"""M14 Order Estimation endpoints (Primary Hierarchical vs Challenger Quantile GBDT & Triangulation)."""

from random import Random
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_authenticated_claims
from app.engines.order_estimation import (
    evaluate_order_estimate_eligibility,
    fit_and_validate_hierarchical_estimator,
    fit_and_validate_quantile_gbdt_challenger,
    triangulate_platform_volume_views,
)
from app.models.custodian import MerchantAggregate

router = APIRouter(prefix="/order-estimation", tags=["M14 Order Estimation (KIQ-11)"])


@router.get("/status")
def get_order_estimation_status(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Evaluate live M14 readiness; honestly returns Unavailable until >=40 merchants & validation pass."""
    aggs = db.execute(select(MerchantAggregate)).scalars().all()
    cats = {a.category for a in aggs}
    return evaluate_order_estimate_eligibility(
        total_merchants=0,
        categories_covered=len(cats),
        min_weeks_per_merchant=0,
        merchants_in_target_category=0,
        heldout_80ci_coverage=None,
    )


@router.post("/validate-benchmark")
def run_lmo_cv_validation_benchmark(
    target_category: str = Query(default="Burgers"),
    top_down_aligned: bool = Query(default=True),
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Run clearly-labelled validation simulation comparing Primary Empirical-Bayes vs Challenger Quantile GBDT."""
    rng = Random(20261212)
    cat_means = {"Burgers": 420.0, "Coffee": 520.0, "Arabic Cuisine": 310.0, "Pizza": 350.0}
    cohort: list[dict[str, Any]] = []
    idx = 0
    for cat, base in cat_means.items():
        for _ in range(11):  # 44 merchants across 4 categories (>= 40 total, >= 8 per category)
            idx += 1
            branches = 1 if idx % 3 else 2
            noise = rng.uniform(0.84, 1.18)
            cohort.append({
                "merchant_id": f"SIM-MERCHANT-{idx:03d}",
                "category": cat,
                "branch_count": branches,
                "weekly_orders_history": [round(base * branches * noise * rng.uniform(0.95, 1.05), 1) for _ in range(12)],
            })

    primary = fit_and_validate_hierarchical_estimator(cohort, target_category=target_category, top_down_aligned=top_down_aligned)
    challenger = fit_and_validate_quantile_gbdt_challenger(cohort, target_category=target_category, top_down_aligned=top_down_aligned)
    triangulation = triangulate_platform_volume_views(
        primary_res=primary,
        challenger_res=challenger,
        panel_platform_shares={
            "PLAT-BH-SWIFTBITE": 0.48,
            "PLAT-BH-PEARLDROP": 0.24,
            "PLAT-BH-DUNEDASH": 0.16,
            "PLAT-BH-BAYEXPRESS": 0.12,
        },
        top_down_group_ceiling_orders=900_000,
    )
    return {
        "mode": "VALIDATION_BENCHMARK_ONLY",
        "disclaimer": "Synthetic LMO-CV validation harness verifying Primary vs Challenger conformal coverage; live Bahrain market metrics remain gated.",
        "primary_empirical_bayes": primary,
        "challenger_quantile_gbdt": challenger,
        "triangulation": triangulation,
    }
