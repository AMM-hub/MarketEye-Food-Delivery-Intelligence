"""Stage 2 Entity Review Assistant (strictly proposes matches; NEVER auto-merges)."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.entity_resolution import score_restaurant_pair
from app.models.reports import AgentRun
from app.models.restaurants import EntityReviewPair, Restaurant, RestaurantBranch, RestaurantBrand


def scan_and_propose_review_pairs(db: Session, max_branches: int = 120) -> dict[str, Any]:
    """Scan branches for mid-band uncertain matches and queue human review items with explanations."""
    rows = db.execute(
        select(RestaurantBranch, Restaurant, RestaurantBrand)
        .join(Restaurant, RestaurantBranch.restaurant_id == Restaurant.restaurant_id)
        .join(RestaurantBrand, Restaurant.brand_id == RestaurantBrand.brand_id)
        .limit(max_branches)
    ).all()

    existing_pairs = {
        tuple(sorted((p.left_branch_id, p.right_branch_id)))
        for p in db.execute(select(EntityReviewPair)).scalars().all()
    }

    proposed_count = 0
    for i in range(len(rows)):
        b_l, _r_l, br_l = rows[i]
        left_dict = {
            "name_en": br_l.name_en,
            "name_ar": br_l.name_ar,
            "latitude": b_l.latitude,
            "longitude": b_l.longitude,
            "block_no": b_l.block_no,
        }
        for j in range(i + 1, len(rows)):
            b_r, _r_r, br_r = rows[j]
            if b_l.branch_id == b_r.branch_id:
                continue
            pair_key = tuple(sorted((b_l.branch_id, b_r.branch_id)))
            if pair_key in existing_pairs:
                continue

            right_dict = {
                "name_en": br_r.name_en,
                "name_ar": br_r.name_ar,
                "latitude": b_r.latitude,
                "longitude": b_r.longitude,
                "block_no": b_r.block_no,
            }
            res = score_restaurant_pair(left_dict, right_dict)
            if res["band"] == "HUMAN_REVIEW":
                existing_pairs.add(pair_key)
                features = dict(res["features"])
                features["assistant_rationale_en"] = (
                    f"Proposed review ({res['score']}): name similarity={features['best_name_sim']}, "
                    f"distance={features['distance_m']}m, same_block={features['same_block']}."
                )
                features["assistant_rationale_ar"] = (
                    f"مقترح مراجعة بشرية ({res['score']}): تشابه الاسم={features['best_name_sim']}، "
                    f"المسافة={features['distance_m']}م."
                )
                db.add(EntityReviewPair(
                    left_branch_id=b_l.branch_id,
                    right_branch_id=b_r.branch_id,
                    match_score=res["score"],
                    feature_breakdown_json=features,
                    decision="PENDING",
                ))
                proposed_count += 1

    db.add(AgentRun(
        agent_name="Stage2EntityReviewAssistant",
        prompt_version="fellegi-sunter-assistant-v1",
        validator_status="PASSED",
        citation_errors_count=0,
    ))
    db.flush()
    return {"branches_scanned": len(rows), "new_review_pairs_proposed": proposed_count}
