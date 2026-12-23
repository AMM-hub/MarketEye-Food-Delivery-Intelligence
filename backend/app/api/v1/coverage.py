"""Restaurant Coverage (KIQ-03), Bilingual Directory & Entity Review Queue endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import InformationClass
from app.core.security import require_admin_or_analyst, require_authenticated_claims
from app.engines.entity_resolution import resolve_review_pair, undo_merge
from app.engines.entity_review_assistant import scan_and_propose_review_pairs
from app.models.restaurants import (
    EntityMergeAudit,
    EntityReviewPair,
    Restaurant,
    RestaurantBranch,
    RestaurantBrand,
)
from app.schemas.api import ReviewDecisionRequest, UndoMergeRequest

router = APIRouter(prefix="/coverage", tags=["Coverage & Entity Resolution (KIQ-03)"])


@router.get("/summary")
def get_coverage_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return separate brand vs branch counts and Bahrain governorate/category breakdowns."""
    brands_count = db.execute(select(func.count()).select_from(RestaurantBrand)).scalar_one()
    restaurants_count = db.execute(select(func.count()).select_from(Restaurant)).scalar_one()
    branches_count = db.execute(select(func.count()).select_from(RestaurantBranch)).scalar_one()
    pending_reviews = db.execute(
        select(func.count()).select_from(EntityReviewPair).where(EntityReviewPair.decision == "PENDING")
    ).scalar_one()

    gov_rows = db.execute(
        select(RestaurantBranch.governorate, func.count(RestaurantBranch.branch_id))
        .group_by(RestaurantBranch.governorate)
        .order_by(desc(func.count(RestaurantBranch.branch_id)))
    ).all()

    cat_rows = db.execute(
        select(RestaurantBrand.primary_category, func.count(RestaurantBrand.brand_id))
        .group_by(RestaurantBrand.primary_category)
        .order_by(desc(func.count(RestaurantBrand.brand_id)))
        .limit(12)
    ).all()

    return {
        "sample_frame": "Bahrain iGA Open Data GIS Census (data.gov.bh SRC-007) — Physical outlets; platform-app coverage pending approved platform feeds.",
        "information_class": InformationClass.VERIFIED.value,
        "counts": {
            "distinct_brands": brands_count,
            "canonical_restaurants": restaurants_count,
            "physical_branches": branches_count,
            "pending_entity_reviews": pending_reviews,
        },
        "by_governorate": [{"governorate": g, "branches": c} for g, c in gov_rows],
        "by_category": [{"category": cat, "brands": c} for cat, c in cat_rows],
    }


@router.get("/restaurants")
def list_restaurants(
    q: str = "",
    governorate: str = "",
    category: str = "",
    block_no: str = "",
    sort_by: str = "name_en",
    sort_dir: str = "asc",
    limit: int = 50,
    offset: int = 0,
    paginated: bool = False,
    db: Session = Depends(get_db),
) -> list[dict[str, Any]] | dict[str, Any]:
    """Query canonical Bahrain restaurant brands & branches (Arabic + English) with filter-before-limit."""
    stmt = (
        select(RestaurantBranch, Restaurant, RestaurantBrand)
        .join(Restaurant, RestaurantBranch.restaurant_id == Restaurant.restaurant_id)
        .join(RestaurantBrand, Restaurant.brand_id == RestaurantBrand.brand_id)
        .order_by(RestaurantBrand.name_en, RestaurantBranch.branch_id)
    )
    rows = db.execute(stmt).all()

    gov_upper = governorate.strip().upper()
    cat_lower = category.strip().lower()
    block_str = block_no.strip()
    q_low = q.strip().lower()

    all_govs: set[str] = set()
    all_cats: set[str] = set()
    filtered: list[dict[str, Any]] = []

    for branch, rest, brand in rows:
        if branch.governorate:
            all_govs.add(branch.governorate)
        if brand.primary_category:
            all_cats.add(brand.primary_category)

        if gov_upper and (branch.governorate or "").upper() != gov_upper:
            continue
        if cat_lower and (brand.primary_category or "").lower() != cat_lower:
            continue
        if block_str and str(branch.block_no or "") != block_str:
            continue

        if q_low:
            haystacks = [
                (brand.name_en or "").lower(),
                (brand.name_ar or "").lower(),
                (branch.branch_name_en or "").lower(),
                (branch.branch_name_ar or "").lower(),
                (brand.primary_category or "").lower(),
                str(branch.block_no or "").lower(),
            ]
            if not any(q_low in h for h in haystacks):
                continue

        filtered.append({
            "branch_id": branch.branch_id,
            "restaurant_id": rest.restaurant_id,
            "name_en": brand.name_en,
            "name_ar": brand.name_ar,
            "category": brand.primary_category,
            "governorate": branch.governorate,
            "block_no": branch.block_no,
            "latitude": branch.latitude,
            "longitude": branch.longitude,
            "evidence_id": branch.evidence_id,
        })

    reverse = sort_dir.strip().lower() == "desc"
    if sort_by == "name_ar":
        filtered.sort(key=lambda r: (r["name_ar"] or r["name_en"] or "").lower(), reverse=reverse)
    elif sort_by == "category":
        filtered.sort(key=lambda r: (r["category"] or "").lower(), reverse=reverse)
    elif sort_by == "governorate":
        filtered.sort(key=lambda r: (r["governorate"] or "").lower(), reverse=reverse)
    elif sort_by == "block_no":
        filtered.sort(key=lambda r: (r["block_no"] is None, r["block_no"] or 0), reverse=reverse)
    else:
        filtered.sort(key=lambda r: (r["name_en"] or "").lower(), reverse=reverse)

    safe_limit = max(1, min(limit, 200))
    safe_offset = max(0, offset)
    total = len(filtered)
    page_items = filtered[safe_offset : safe_offset + safe_limit]

    if paginated:
        return {
            "items": page_items,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "facets": {
                "governorates": sorted(all_govs),
                "categories": sorted(all_cats),
            },
        }
    return page_items


@router.get("/review-queue")
def list_entity_review_queue(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return uncertain Entity Resolution pairs queued for human approval + merge audit ledger."""
    pairs = db.execute(select(EntityReviewPair).order_by(desc(EntityReviewPair.created_at))).scalars().all()
    audits = db.execute(select(EntityMergeAudit).order_by(desc(EntityMergeAudit.created_at))).scalars().all()
    branches = {
        b.branch_id: b
        for b in db.execute(select(RestaurantBranch)).scalars().all()
    }
    return {
        "pairs": [
            {
                "pair_id": p.pair_id,
                "left_branch_id": p.left_branch_id,
                "left_name_en": branches[p.left_branch_id].branch_name_en if p.left_branch_id in branches else p.left_branch_id,
                "left_name_ar": branches[p.left_branch_id].branch_name_ar if p.left_branch_id in branches else "",
                "left_governorate": branches[p.left_branch_id].governorate if p.left_branch_id in branches else None,
                "left_block_no": branches[p.left_branch_id].block_no if p.left_branch_id in branches else None,
                "right_branch_id": p.right_branch_id,
                "right_name_en": branches[p.right_branch_id].branch_name_en if p.right_branch_id in branches else p.right_branch_id,
                "right_name_ar": branches[p.right_branch_id].branch_name_ar if p.right_branch_id in branches else "",
                "right_governorate": branches[p.right_branch_id].governorate if p.right_branch_id in branches else None,
                "right_block_no": branches[p.right_branch_id].block_no if p.right_branch_id in branches else None,
                "match_score": p.match_score,
                "features": p.feature_breakdown_json,
                "decision": p.decision,
                "decision_reason": p.decision_reason,
            }
            for p in pairs
        ],
        "merge_audits": [
            {
                "merge_id": a.merge_id,
                "pair_id": a.pair_id,
                "canonical_restaurant_id": a.canonical_restaurant_id,
                "merged_restaurant_id": a.merged_restaurant_id,
                "merge_method": a.merge_method,
                "is_undone": a.is_undone,
                "undo_reason": a.undo_reason,
                "created_at": a.created_at,
            }
            for a in audits
        ],
    }


@router.post("/review-queue/{pair_id}/resolve")
def resolve_entity_pair(
    pair_id: str,
    body: ReviewDecisionRequest,
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Approve or reject uncertain match pair."""
    actor = claims["sub"]
    try:
        pair = resolve_review_pair(db, pair_id, body.decision, actor, body.reason)
        db.commit()
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"pair_id": pair.pair_id, "decision": pair.decision}


@router.post("/merges/{merge_id}/undo")
def undo_entity_merge(
    merge_id: str,
    body: UndoMergeRequest,
    claims: dict[str, Any] = Depends(require_admin_or_analyst),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Reverse an accidental entity merge."""
    actor = claims["sub"]
    try:
        audit = undo_merge(db, merge_id, actor, body.reason)
        db.commit()
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"merge_id": audit.merge_id, "is_undone": audit.is_undone}


@router.post("/scan-candidates")
def scan_review_candidates(
    claims: dict[str, Any] = Depends(require_authenticated_claims),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Run Stage 2 Entity Review Assistant over Bahrain branches without auto-merging."""
    res = scan_and_propose_review_pairs(db)
    db.commit()
    return res
