"""M14 Order Volume Estimation: Primary Empirical-Bayes, Challenger Quantile GBDT, LMO-CV & 3-View Triangulation."""

import math
from statistics import mean, median
from typing import Any

from app.core.enums import InformationClass

MIN_MERCHANTS_TOTAL = 40
MIN_CATEGORIES_TOTAL = 4
MIN_WEEKS_HISTORY = 12
MIN_MERCHANTS_IN_CATEGORY = 8
NOMINAL_COVERAGE = 0.80
MAX_COVERAGE_DRIFT = 0.05


def evaluate_order_estimate_eligibility(
    total_merchants: int,
    categories_covered: int,
    min_weeks_per_merchant: int,
    merchants_in_target_category: int,
    heldout_80ci_coverage: float | None,
    top_down_aligned: bool = True,
) -> dict[str, Any]:
    """Enforce Directive v2 M14 publication thresholds before any estimate is released."""
    unmet: list[str] = []
    if total_merchants < MIN_MERCHANTS_TOTAL:
        unmet.append(f"total_merchants={total_merchants} < {MIN_MERCHANTS_TOTAL}")
    if categories_covered < MIN_CATEGORIES_TOTAL:
        unmet.append(f"categories_covered={categories_covered} < {MIN_CATEGORIES_TOTAL}")
    if min_weeks_per_merchant < MIN_WEEKS_HISTORY:
        unmet.append(f"min_weeks_history={min_weeks_per_merchant} < {MIN_WEEKS_HISTORY}")
    if merchants_in_target_category < MIN_MERCHANTS_IN_CATEGORY:
        unmet.append(f"category_merchants={merchants_in_target_category} < {MIN_MERCHANTS_IN_CATEGORY}")
    if heldout_80ci_coverage is None or abs(heldout_80ci_coverage - NOMINAL_COVERAGE) > MAX_COVERAGE_DRIFT:
        unmet.append(
            f"heldout_80ci_coverage={heldout_80ci_coverage} outside [{NOMINAL_COVERAGE - MAX_COVERAGE_DRIFT:.2f}, {NOMINAL_COVERAGE + MAX_COVERAGE_DRIFT:.2f}]"
        )
    if not top_down_aligned:
        unmet.append("top_down_and_panel_views_diverged")

    if unmet:
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "message": "Insufficient evidence for a reliable order-volume estimate.",
            "unmet_thresholds": unmet,
        }

    return {
        "eligible": True,
        "information_class": InformationClass.ESTIMATED.value,
        "message": "All M14 leave-merchant-out & triangulation gates satisfied.",
        "unmet_thresholds": [],
    }


def _merchant_log_rate(row: dict[str, Any]) -> float:
    branches = max(1, row.get("branch_count", 1))
    return math.log1p(max(0.0, mean(row["weekly_orders_history"]) / branches))


def fit_and_validate_hierarchical_estimator(
    merchant_records: list[dict[str, Any]],
    target_category: str,
    top_down_aligned: bool = True,
) -> dict[str, Any]:
    """Fit Primary Empirical-Bayes hierarchical model across categories/branches and run LMO-CV."""
    if not merchant_records:
        return evaluate_order_estimate_eligibility(0, 0, 0, 0, None, top_down_aligned)

    total_merchants = len(merchant_records)
    categories = sorted({m["category"] for m in merchant_records})
    min_weeks = min(len(m["weekly_orders_history"]) for m in merchant_records)
    target_merchants = [m for m in merchant_records if m["category"] == target_category]

    def _fit_predict(train_rows: list[dict[str, Any]], test_row: dict[str, Any]) -> tuple[float, float, float]:
        train_rates = [_merchant_log_rate(r) for r in train_rows]
        grand_mu = mean(train_rates)

        cat_rates = [_merchant_log_rate(r) for r in train_rows if r["category"] == test_row["category"]]
        n_c = len(cat_rates)
        weight = n_c / (n_c + 4.0) if n_c > 0 else 0.0
        cat_mu = (weight * mean(cat_rates) + (1.0 - weight) * grand_mu) if n_c > 0 else grand_mu

        by_cat: dict[str, list[float]] = {}
        for r in train_rows:
            by_cat.setdefault(r["category"], []).append(_merchant_log_rate(r))

        all_resids: list[float] = []
        for vals in by_cat.values():
            w_c = len(vals) / (len(vals) + 4.0)
            mu_c = w_c * mean(vals) + (1.0 - w_c) * grand_mu
            for v in vals:
                all_resids.append(abs(v - mu_c))

        resids_sorted = sorted(all_resids) or [0.25]
        conf_idx = min(len(resids_sorted) - 1, max(0, math.ceil(0.80 * (len(resids_sorted) + 1)) - 1))
        half_width = max(0.08, resids_sorted[conf_idx])

        branches = max(1, test_row.get("branch_count", 1))
        pred_mid = max(0.0, math.expm1(cat_mu) * branches)
        pred_low = max(0.0, math.expm1(cat_mu - half_width) * branches)
        pred_high = max(pred_low, math.expm1(cat_mu + half_width) * branches)
        return pred_low, pred_mid, pred_high

    covered = 0
    for idx, holdout in enumerate(merchant_records):
        train_set = merchant_records[:idx] + merchant_records[idx + 1 :]
        low, _mid, high = _fit_predict(train_set, holdout)
        actual_mean = mean(holdout["weekly_orders_history"])
        if low <= actual_mean <= high:
            covered += 1

    lmo_coverage = round(covered / total_merchants, 4)
    gate = evaluate_order_estimate_eligibility(
        total_merchants=total_merchants,
        categories_covered=len(categories),
        min_weeks_per_merchant=min_weeks,
        merchants_in_target_category=len(target_merchants),
        heldout_80ci_coverage=lmo_coverage,
        top_down_aligned=top_down_aligned,
    )

    if not gate["eligible"]:
        gate["lmo_80ci_coverage"] = lmo_coverage
        return gate

    rep_low, rep_mid, rep_high = _fit_predict(
        merchant_records, {"category": target_category, "branch_count": 1}
    )
    return {
        "eligible": True,
        "information_class": InformationClass.ESTIMATED.value,
        "model_version": "empirical-bayes-lmo-v1",
        "target_category": target_category,
        "reference_sample_size": total_merchants,
        "lmo_80ci_coverage": lmo_coverage,
        "per_branch_weekly_range": [round(rep_low), round(rep_high)],
        "per_branch_weekly_point": round(rep_mid),
        "assumptions": "Log-normal partial pooling across Bahrain categories; non-universal review proxies excluded.",
    }


def _quantile_value(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    pos = max(0.0, min(len(s) - 1.0, q * (len(s) - 1)))
    lo = int(math.floor(pos))
    hi = min(len(s) - 1, lo + 1)
    frac = pos - lo
    return s[lo] * (1.0 - frac) + s[hi] * frac


def _pinball_loss(y_true: float, y_pred: float, q: float) -> float:
    diff = y_true - y_pred
    return max(q * diff, (q - 1.0) * diff)


def _train_quantile_boosted_stumps(
    rows: list[dict[str, Any]],
    q: float,
    n_trees: int = 8,
    lr: float = 0.35,
) -> tuple[float, list[tuple[str, str, float, float]]]:
    """Train pure-Python gradient boosted stumps optimizing pinball loss at quantile q."""
    ys = [_merchant_log_rate(r) for r in rows]
    base = _quantile_value(ys, q)
    preds = [base for _ in ys]
    cats = sorted({r["category"] for r in rows})
    stumps: list[tuple[str, str, float, float]] = []

    for _ in range(n_trees):
        # Negative subgradient of pinball loss wrt F
        grads = [q if ys[i] > preds[i] else (q - 1.0) for i in range(len(ys))]
        best_sse = float("inf")
        best_stump: tuple[str, str, float, float] | None = None

        for cat in cats:
            yes_idx = [i for i, r in enumerate(rows) if r["category"] == cat]
            no_idx = [i for i, r in enumerate(rows) if r["category"] != cat]
            if not yes_idx or not no_idx:
                continue
            m_yes = mean(grads[i] for i in yes_idx)
            m_no = mean(grads[i] for i in no_idx)
            sse = sum((grads[i] - m_yes) ** 2 for i in yes_idx) + sum((grads[i] - m_no) ** 2 for i in no_idx)
            if sse < best_sse:
                best_sse = sse
                res_yes = _quantile_value([ys[i] - preds[i] for i in yes_idx], q)
                res_no = _quantile_value([ys[i] - preds[i] for i in no_idx], q)
                best_stump = (cat, "cat_eq", res_yes * lr, res_no * lr)

        if best_stump is None:
            break
        cat_match, _op, v_yes, v_no = best_stump
        stumps.append(best_stump)
        for i, r in enumerate(rows):
            preds[i] += v_yes if r["category"] == cat_match else v_no

    return base, stumps


def _predict_stumps(base: float, stumps: list[tuple[str, str, float, float]], row: dict[str, Any]) -> float:
    val = base
    cat = row["category"]
    for cat_match, _op, v_yes, v_no in stumps:
        val += v_yes if cat == cat_match else v_no
    return val


def fit_and_validate_quantile_gbdt_challenger(
    merchant_records: list[dict[str, Any]],
    target_category: str,
    top_down_aligned: bool = True,
) -> dict[str, Any]:
    """Fit Challenger Quantile GBDT with Conformalized Quantile Regression & LMO-CV."""
    if not merchant_records:
        return evaluate_order_estimate_eligibility(0, 0, 0, 0, None, top_down_aligned)

    total_merchants = len(merchant_records)
    categories = sorted({m["category"] for m in merchant_records})
    min_weeks = min(len(m["weekly_orders_history"]) for m in merchant_records)
    target_merchants = [m for m in merchant_records if m["category"] == target_category]

    def _fit_predict_cqr(train_rows: list[dict[str, Any]], test_row: dict[str, Any]) -> tuple[float, float, float, float]:
        b10, s10 = _train_quantile_boosted_stumps(train_rows, q=0.10)
        b50, s50 = _train_quantile_boosted_stumps(train_rows, q=0.50)
        b90, s90 = _train_quantile_boosted_stumps(train_rows, q=0.90)

        # Conformalized Quantile Regression (CQR) finite-sample adjustment on train residuals
        scores: list[float] = []
        for r in train_rows:
            y = _merchant_log_rate(r)
            lo_r = _predict_stumps(b10, s10, r)
            hi_r = _predict_stumps(b90, s90, r)
            scores.append(max(lo_r - y, y - hi_r))
        scores_sorted = sorted(scores) or [0.15]
        c_idx = min(len(scores_sorted) - 1, max(0, math.ceil(0.80 * (len(scores_sorted) + 1)) - 1))
        q_conf = max(0.02, scores_sorted[c_idx])

        lo_log = _predict_stumps(b10, s10, test_row) - q_conf
        mid_log = _predict_stumps(b50, s50, test_row)
        hi_log = _predict_stumps(b90, s90, test_row) + q_conf

        branches = max(1, test_row.get("branch_count", 1))
        pred_low = max(0.0, math.expm1(lo_log) * branches)
        pred_mid = max(pred_low, math.expm1(mid_log) * branches)
        pred_high = max(pred_mid, math.expm1(hi_log) * branches)
        return pred_low, pred_mid, pred_high, _pinball_loss(_merchant_log_rate(test_row), mid_log, 0.50)

    covered = 0
    abs_errs: list[float] = []
    pinballs: list[float] = []
    for idx, holdout in enumerate(merchant_records):
        train_set = merchant_records[:idx] + merchant_records[idx + 1 :]
        low, mid, high, pb = _fit_predict_cqr(train_set, holdout)
        actual_mean = mean(holdout["weekly_orders_history"])
        if low <= actual_mean <= high:
            covered += 1
        abs_errs.append(abs(actual_mean - mid))
        pinballs.append(pb)

    lmo_coverage = round(covered / total_merchants, 4)
    gate = evaluate_order_estimate_eligibility(
        total_merchants=total_merchants,
        categories_covered=len(categories),
        min_weeks_per_merchant=min_weeks,
        merchants_in_target_category=len(target_merchants),
        heldout_80ci_coverage=lmo_coverage,
        top_down_aligned=top_down_aligned,
    )
    if not gate["eligible"]:
        gate["lmo_80ci_coverage"] = lmo_coverage
        gate["model_version"] = "quantile-gbdt-cqr-v1"
        return gate

    rep_low, rep_mid, rep_high, _ = _fit_predict_cqr(
        merchant_records, {"category": target_category, "branch_count": 1, "weekly_orders_history": [1.0]}
    )
    return {
        "eligible": True,
        "information_class": InformationClass.ESTIMATED.value,
        "model_version": "quantile-gbdt-cqr-v1",
        "target_category": target_category,
        "reference_sample_size": total_merchants,
        "lmo_80ci_coverage": lmo_coverage,
        "lmo_mae_weekly_orders": round(mean(abs_errs), 2),
        "lmo_median_pinball_loss": round(median(pinballs), 4),
        "per_branch_weekly_range": [round(rep_low), round(rep_high)],
        "per_branch_weekly_point": round(rep_mid),
        "assumptions": "Pure-Python pinball-loss Quantile GBDT with finite-sample Conformalized Quantile Regression (CQR).",
    }


def triangulate_platform_volume_views(
    primary_res: dict[str, Any],
    challenger_res: dict[str, Any],
    panel_platform_shares: dict[str, float],
    top_down_group_ceiling_orders: int,
    active_bahrain_branches_estimate: int = 1200,
    multi_platform_overlap_rate: float = 0.22,
) -> dict[str, Any]:
    """Triangulate Bottom-Up (Primary + Challenger), Panel Split, and Top-Down Disclosure Ceiling.

    Deduplicates multi-platform overlap and refuses to publish if models diverge or exceed ceiling.
    """
    if not primary_res.get("eligible") or not challenger_res.get("eligible"):
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "message": "Insufficient evidence for a reliable order-volume estimate.",
            "reasons": ["One or both estimation models did not meet M14 publication thresholds."],
        }

    p_mid = primary_res["per_branch_weekly_point"]
    c_mid = challenger_res["per_branch_weekly_point"]
    divergence = abs(p_mid - c_mid) / max(1.0, (p_mid + c_mid) / 2.0)
    if divergence > 0.40:
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "message": "Insufficient evidence for a reliable order-volume estimate.",
            "reasons": [f"Primary vs Challenger divergence {divergence:.1%} > 40% limit."],
        }

    # De-duplicate multi-homed merchant orders across platforms before summing market total
    dedup_factor = 1.0 / (1.0 + max(0.0, multi_platform_overlap_rate))
    blended_low = round(
        ((primary_res["per_branch_weekly_range"][0] + challenger_res["per_branch_weekly_range"][0]) / 2.0)
        * active_bahrain_branches_estimate
        * dedup_factor
    )
    blended_high = round(
        ((primary_res["per_branch_weekly_range"][1] + challenger_res["per_branch_weekly_range"][1]) / 2.0)
        * active_bahrain_branches_estimate
        * dedup_factor
    )

    if blended_low > top_down_group_ceiling_orders:
        return {
            "eligible": False,
            "information_class": InformationClass.UNAVAILABLE.value,
            "message": "Insufficient evidence for a reliable order-volume estimate.",
            "reasons": [
                f"Implied Bahrain low weekly orders ({blended_low}) exceeds corporate ceiling ({top_down_group_ceiling_orders})."
            ],
        }

    capped_high = min(blended_high, top_down_group_ceiling_orders)
    share_sum = sum(panel_platform_shares.values()) or 1.0
    platform_ranges = {}
    for plt_id, raw_share in panel_platform_shares.items():
        w = raw_share / share_sum
        platform_ranges[plt_id] = {
            "share": round(w, 3),
            "weekly_orders_range": [round(blended_low * w), round(capped_high * w)],
        }

    return {
        "eligible": True,
        "information_class": InformationClass.ESTIMATED.value,
        "model_versions": [primary_res["model_version"], challenger_res["model_version"]],
        "model_divergence_pct": round(divergence * 100.0, 2),
        "deduplicated_overlap_factor": round(dedup_factor, 3),
        "bahrain_weekly_orders_range": [blended_low, capped_high],
        "top_down_ceiling_weekly_orders": top_down_group_ceiling_orders,
        "by_platform": platform_ranges,
    }
