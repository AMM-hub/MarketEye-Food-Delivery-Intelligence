"""M17 Opportunity Finder & M18 Competitor Behavior Prediction with Walk-Forward Back-Testing."""

from datetime import datetime, timezone
import math
from statistics import mean
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.enums import InformationClass
from app.engines.geo_intelligence import compute_bahrain_geo_coverage
from app.engines.temporal_and_signals import evaluate_temporal_baseline_readiness
from app.models.expansion import ForecastRecord

MIN_BACKTEST_FOLDS = 4
MAX_BRIER_SCORE = 0.22


def find_market_opportunities(db: Session, radius_km: float = 2.5) -> dict[str, Any]:
    """M17 Opportunity Finder: identifies thin area x category supply gaps strictly as Hypothesis.

    Supply gap never equates to proven demand (demand_proven is always False).
    """
    geo = compute_bahrain_geo_coverage(db, radius_km=radius_km)
    opportunities: list[dict[str, Any]] = []

    target_categories = ("Burgers", "Coffee", "Arabic Cuisine")
    for probe in geo["probes"]:
        top_cats = dict(probe["top_categories"])
        outlets_n = probe["outlets_within_radius"]
        for cat in target_categories:
            cat_count = top_cats.get(cat, 0)
            if cat_count <= 1 or probe["is_thin_supply"]:
                gap_score = round(max(0.1, 1.0 - min(cat_count, 5) * 0.18), 2)
                opportunities.append({
                    "opportunity_id": f"OPP-{probe['probe_id']}-{cat.upper().replace(' ', '_')}",
                    "probe_id": probe["probe_id"],
                    "area_name_en": probe["area_name_en"],
                    "area_name_ar": probe["area_name_ar"],
                    "governorate": probe["governorate"],
                    "category": cat,
                    "observed_category_outlets": cat_count,
                    "total_outlets_within_radius": outlets_n,
                    "supply_gap_score": gap_score,
                    "information_class": InformationClass.HYPOTHESIS.value,
                    "demand_proven": False,
                    "statement_en": (
                        f"Thin observed supply for {cat} near {probe['area_name_en']} ({cat_count} outlet(s) within {radius_km} km); "
                        "low supply does not prove unmet consumer demand."
                    ),
                    "statement_ar": (
                        f"ندرة نسبية في المعروض لفئة {cat} قرب {probe['area_name_ar']} ({cat_count} فرع ضمن {radius_km} كم)؛ "
                        "قلة المعروض لا تعني بالضرورة وجود طلب مؤكد."
                    ),
                    "alternative_explanations": "Lower residential density, offline walk-in dining preference, or adjacent mall cannibalization.",
                    "supporting_evidence_ids": [m["evidence_id"] for m in geo["outlet_markers"][:2]],
                })

    opportunities.sort(key=lambda x: x["supply_gap_score"], reverse=True)
    return {
        "disclaimer": "Supply gaps are strictly Hypothesis records; demand_proven is ALWAYS False without independent demand signals.",
        "demand_proven": False,
        "count": len(opportunities),
        "opportunities": opportunities[:20],
    }


def evaluate_prediction_gate(db: Session) -> dict[str, Any]:
    """M18 Live Forecast Gate: requires >=180 days history AND walk-forward back-tested forecasts."""
    temporal = evaluate_temporal_baseline_readiness(db)
    stored = db.execute(
        select(ForecastRecord).order_by(desc(ForecastRecord.created_at))
    ).scalars().all()
    passing = [f for f in stored if f.backtest_passed and f.information_class == InformationClass.PREDICTION.value]

    if not temporal["eligible"] or not passing:
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "temporal_readiness": temporal,
            "message": "M18 forecasts withheld until >=180 days history and passing walk-forward back-test exist.",
            "forecasts": [],
        }

    return {
        "eligible": True,
        "information_class": InformationClass.PREDICTION.value,
        "temporal_readiness": temporal,
        "message": "M18 Prediction gate active with passing walk-forward back-tests.",
        "forecasts": [
            {
                "forecast_id": f.forecast_id,
                "platform_id": f.platform_id,
                "horizon_days": f.horizon_days,
                "event_type": f.event_type,
                "statement_en": f.statement_en,
                "probability": f.probability,
                "backtest_brier_score": f.backtest_brier_score,
                "disproof_criteria": f.disproof_criteria,
                "information_class": f.information_class,
            }
            for f in passing
        ],
    }


def run_walk_forward_backtest(
    series: list[dict[str, Any]],
    horizon_days: int = 30,
) -> dict[str, Any]:
    """Run expanding-window walk-forward back-test over historical binary competitor events.

    Each series element: {"observed_date": date|str, "promo_velocity": float, "fee_delta": float, "occurred": bool}.
    Only emits InformationClass.PREDICTION when folds >= 4 and Brier score <= 0.22.
    """
    if len(series) < 8:
        return {
            "backtest_passed": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "folds": 0,
            "brier_score": None,
            "message": f"At least 8 historical periods required for walk-forward back-test (got {len(series)}).",
        }

    brier_errors: list[float] = []
    fold_predictions: list[dict[str, Any]] = []
    start_idx = max(4, len(series) // 2)

    for idx in range(start_idx, len(series)):
        train = series[:idx]
        test = series[idx]

        base_rate = mean(1.0 if pt["occurred"] else 0.0 for pt in train)
        pos_pts = [pt for pt in train if pt["occurred"]]
        neg_pts = [pt for pt in train if not pt["occurred"]]
        pos_vel = mean(pt["promo_velocity"] for pt in pos_pts) if pos_pts else 0.5
        neg_vel = mean(pt["promo_velocity"] for pt in neg_pts) if neg_pts else 0.0

        # Logistic log-odds score from velocity separation + fee pressure
        vel_diff = abs(test["promo_velocity"] - neg_vel) - abs(test["promo_velocity"] - pos_vel)
        logit_prior = math.log(max(0.05, min(0.95, base_rate)) / (1.0 - max(0.05, min(0.95, base_rate))))
        z = logit_prior + 2.2 * vel_diff + 1.5 * float(test["fee_delta"])
        prob = round(1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, z)))), 4)

        y = 1.0 if test["occurred"] else 0.0
        brier_errors.append((prob - y) ** 2)
        fold_predictions.append({
            "observed_date": str(test["observed_date"]),
            "predicted_probability": prob,
            "actual_occurred": bool(test["occurred"]),
        })

    folds = len(brier_errors)
    mean_brier = round(mean(brier_errors), 4) if brier_errors else 1.0
    passed = folds >= MIN_BACKTEST_FOLDS and mean_brier <= MAX_BRIER_SCORE
    next_prob = fold_predictions[-1]["predicted_probability"] if fold_predictions else None

    return {
        "backtest_passed": passed,
        "information_class": InformationClass.PREDICTION.value if passed else InformationClass.UNAVAILABLE.value,
        "horizon_days": horizon_days,
        "folds": folds,
        "brier_score": mean_brier,
        "max_allowed_brier": MAX_BRIER_SCORE,
        "calibrated_next_horizon_probability": next_prob if passed else None,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "fold_details": fold_predictions,
        "message": (
            f"Walk-forward back-test passed across {folds} folds (Brier={mean_brier:.3f} <= {MAX_BRIER_SCORE})."
            if passed
            else f"Back-test failed (folds={folds}, Brier={mean_brier:.3f}); forecast withheld as Unavailable."
        ),
    }
