"""Restaurant identity hierarchy, bilingual attributes, entity review & ownership models."""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class RestaurantGroup(Base, TimestampMixin):
    """Holding / multi-brand group (e.g., Crescent Hospitality, Harbor Burger, Marina Retail, CloudFork)."""

    __tablename__ = "restaurant_groups"

    group_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)


class Company(Base, TimestampMixin):
    """Legal registered CR business entity (from Commercial Registry)."""

    __tablename__ = "companies"

    company_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    group_id: Mapped[str | None] = mapped_column(ForeignKey("restaurant_groups.group_id"), index=True)
    legal_name_en: Mapped[str] = mapped_column(String(240), nullable=False)
    legal_name_ar: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    sijilat_cr_no: Mapped[str | None] = mapped_column(String(64), unique=True)
    cr_status: Mapped[str] = mapped_column(String(32), default="Unverified", nullable=False)


class RestaurantBrand(Base, TimestampMixin):
    """Consumer-facing brand identity (never conflated with physical branches)."""

    __tablename__ = "restaurant_brands"

    brand_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    company_id: Mapped[str | None] = mapped_column(ForeignKey("companies.company_id"), index=True)
    name_en: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    name_ar: Mapped[str] = mapped_column(String(240), default="", nullable=False, index=True)
    normalized_en: Mapped[str] = mapped_column(String(240), nullable=False, index=True)
    normalized_ar: Mapped[str] = mapped_column(String(240), default="", nullable=False, index=True)
    primary_category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    website: Mapped[str | None] = mapped_column(String(300))


class Restaurant(Base, TimestampMixin):
    """Canonical unified restaurant record (e.g., REST-0001)."""

    __tablename__ = "restaurants"

    restaurant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    brand_id: Mapped[str] = mapped_column(ForeignKey("restaurant_brands.brand_id"), nullable=False, index=True)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    is_cloud_kitchen_brand: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.source_id"), nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class RestaurantBranch(Base, TimestampMixin):
    """Physical or virtual branch outlet anchored to Bahrain Block & Governorate."""

    __tablename__ = "restaurant_branches"

    branch_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.restaurant_id"), nullable=False, index=True)
    branch_name_en: Mapped[str] = mapped_column(String(240), nullable=False)
    branch_name_ar: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    governorate: Mapped[str] = mapped_column(String(64), default="UNKNOWN", nullable=False, index=True)
    block_no: Mapped[int | None] = mapped_column(Integer, index=True)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    shared_kitchen_hub: Mapped[str | None] = mapped_column(String(120))
    external_source_key: Mapped[str | None] = mapped_column(String(128), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class RestaurantPlatformListing(Base, TimestampMixin):
    """Observable listing linking a branch to a delivery platform."""

    __tablename__ = "restaurant_platform_listings"

    listing_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    branch_id: Mapped[str] = mapped_column(ForeignKey("restaurant_branches.branch_id"), nullable=False, index=True)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    platform_store_name: Mapped[str] = mapped_column(String(240), nullable=False)
    platform_store_key: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class OwnershipRelationship(Base, TimestampMixin):
    """Corporate relationship edge; Verified requires official CR/filing evidence."""

    __tablename__ = "ownership_relationships"

    rel_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    parent_type: Mapped[str] = mapped_column(String(32), nullable=False)
    parent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    child_type: Mapped[str] = mapped_column(String(32), nullable=False)
    child_id: Mapped[str] = mapped_column(String(64), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(32), nullable=False)  # OWNS / OPERATES / SUBSIDIARY_OF
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EntityReviewPair(Base, TimestampMixin):
    """Human review queue for uncertain Fellegi-Sunter candidate matches."""

    __tablename__ = "entity_review_pairs"

    pair_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    left_branch_id: Mapped[str] = mapped_column(ForeignKey("restaurant_branches.branch_id"), nullable=False)
    right_branch_id: Mapped[str] = mapped_column(ForeignKey("restaurant_branches.branch_id"), nullable=False)
    match_score: Mapped[float] = mapped_column(Float, nullable=False)
    feature_breakdown_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    decision: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False, index=True)  # PENDING/MERGED/REJECTED
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(Text)


class EntityMergeAudit(Base):
    """Reversible merge ledger supporting Undo Merge."""

    __tablename__ = "entity_merge_audits"

    merge_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    pair_id: Mapped[str | None] = mapped_column(ForeignKey("entity_review_pairs.pair_id"))
    canonical_restaurant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    merged_restaurant_id: Mapped[str] = mapped_column(String(64), nullable=False)
    merge_method: Mapped[str] = mapped_column(String(32), nullable=False)  # AUTO / HUMAN_APPROVED
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    is_undone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    undo_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
