"""Canonical Restaurant Profile & M05 Bilingual Product Matcher endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import OwnershipStatus
from app.core.security import require_authenticated_claims
from app.engines.entity_resolution import score_product_pair
from app.engines.ownership_graph import is_company_cr_verified
from app.models.governance import DetectedChange
from app.models.restaurants import (
    Company,
    EntityMergeAudit,
    OwnershipRelationship,
    Restaurant,
    RestaurantBranch,
    RestaurantBrand,
    RestaurantGroup,
    RestaurantPlatformListing,
)
from app.schemas.api import ProductMatchRequest

router = APIRouter(prefix="/restaurants", tags=["Canonical Restaurant Profiles (M01-M05)"])


@router.get("/{restaurant_id}")
def get_restaurant_profile(restaurant_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return canonical identity, group ownership, branches, platform listings & audit trail."""
    rest = db.execute(
        select(Restaurant).where(Restaurant.restaurant_id == restaurant_id)
    ).scalar_one_or_none()
    if rest is None:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")

    brand = db.execute(
        select(RestaurantBrand).where(RestaurantBrand.brand_id == rest.brand_id)
    ).scalar_one()
    company = (
        db.execute(select(Company).where(Company.company_id == brand.company_id)).scalar_one_or_none()
        if brand.company_id
        else None
    )
    group = (
        db.execute(select(RestaurantGroup).where(RestaurantGroup.group_id == company.group_id)).scalar_one_or_none()
        if company and company.group_id
        else None
    )

    branches = db.execute(
        select(RestaurantBranch).where(RestaurantBranch.restaurant_id == rest.restaurant_id)
    ).scalars().all()
    branch_ids = [b.branch_id for b in branches]

    listings = (
        db.execute(
            select(RestaurantPlatformListing).where(RestaurantPlatformListing.branch_id.in_(branch_ids))
        ).scalars().all()
        if branch_ids
        else []
    )
    ownership_rels = db.execute(
        select(OwnershipRelationship).where(OwnershipRelationship.child_id == brand.brand_id)
    ).scalars().all()

    changes = db.execute(
        select(DetectedChange)
        .where(DetectedChange.entity_id.in_(branch_ids + [rest.restaurant_id, brand.brand_id]))
        .order_by(desc(DetectedChange.detected_at))
        .limit(25)
    ).scalars().all()

    merges = db.execute(
        select(EntityMergeAudit).where(
            EntityMergeAudit.canonical_restaurant_id.in_(branch_ids + [rest.restaurant_id])
            | EntityMergeAudit.merged_restaurant_id.in_(branch_ids + [rest.restaurant_id])
        )
    ).scalars().all()

    return {
        "restaurant_id": rest.restaurant_id,
        "country_code": rest.country_code,
        "is_cloud_kitchen_brand": rest.is_cloud_kitchen_brand,
        "evidence_id": rest.evidence_id,
        "brand": {
            "brand_id": brand.brand_id,
            "name_en": brand.name_en,
            "name_ar": brand.name_ar,
            "normalized_en": brand.normalized_en,
            "normalized_ar": brand.normalized_ar,
            "primary_category": brand.primary_category,
            "website": brand.website,
        },
        "ownership": {
            "group_name_en": group.name_en if group else None,
            "group_name_ar": group.name_ar if group else None,
            "company_legal_name": company.legal_name_en if company else None,
            "sijilat_cr_no": company.sijilat_cr_no if company else None,
            "verification_status": (
                ownership_rels[0].verification_status
                if ownership_rels
                else (
                    OwnershipStatus.VERIFIED.value
                    if is_company_cr_verified(company)
                    else OwnershipStatus.UNVERIFIED.value
                )
            ),
            "relationships": [
                {
                    "rel_id": r.rel_id,
                    "relationship_type": r.relationship_type,
                    "verification_status": r.verification_status,
                    "confidence_score": r.confidence_score,
                    "evidence_id": r.evidence_id,
                }
                for r in ownership_rels
            ],
        },
        "branches": [
            {
                "branch_id": b.branch_id,
                "branch_name_en": b.branch_name_en,
                "branch_name_ar": b.branch_name_ar,
                "governorate": b.governorate,
                "block_no": b.block_no,
                "latitude": b.latitude,
                "longitude": b.longitude,
                "evidence_id": b.evidence_id,
            }
            for b in branches
        ],
        "platform_listings": [
            {
                "listing_id": lst.listing_id,
                "platform_id": lst.platform_id,
                "platform_store_name": lst.platform_store_name,
                "is_active": lst.is_active,
                "last_observed_at": lst.last_observed_at,
                "evidence_id": lst.evidence_id,
            }
            for lst in listings
        ],
        "recent_changes": [
            {
                "change_id": c.change_id,
                "field_name": c.field_name,
                "previous_value": c.previous_value,
                "new_value": c.new_value,
                "confidence": c.confidence,
                "detected_at": c.detected_at,
                "evidence_id": c.evidence_id,
            }
            for c in changes
        ],
        "merge_audits": [
            {
                "merge_id": m.merge_id,
                "merge_method": m.merge_method,
                "is_undone": m.is_undone,
                "created_at": m.created_at,
            }
            for m in merges
        ],
    }


@router.post("/product-match")
def score_menu_product_pair(
    body: ProductMatchRequest,
    claims: dict[str, Any] = Depends(require_authenticated_claims),
) -> dict[str, Any]:
    """Run bilingual product matching guard (blocks Meal vs Single or Cheese vs Beef false merges)."""
    return score_product_pair(
        {"name": body.left_name, "category": body.left_category},
        {"name": body.right_name, "category": body.right_category},
    )
