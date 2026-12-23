"""M20 Consented Consumer Panel models (pseudonymous + 30-day raw image purge tracking)."""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class PanelMember(Base, TimestampMixin):
    """Pseudonymous Bahrain consumer panelist (real identity remains with agency)."""

    __tablename__ = "panel_members"

    member_uuid: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    governorate: Mapped[str] = mapped_column(String(64), nullable=False)
    probe_area_id: Mapped[str | None] = mapped_column(ForeignKey("probes.probe_id"))
    primary_platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False)
    is_subscriber: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(8), default="ar", nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PanelConsent(Base):
    """PDPL Law No. 30/2018 explicit revocable consent log."""

    __tablename__ = "panel_consents"

    consent_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    member_uuid: Mapped[str] = mapped_column(ForeignKey("panel_members.member_uuid"), nullable=False, index=True)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PanelSubmission(Base, TimestampMixin):
    """Redacted M20 submission enforcing 30-day raw image destruction."""

    __tablename__ = "panel_submissions"

    submission_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    member_uuid: Mapped[str] = mapped_column(ForeignKey("panel_members.member_uuid"), nullable=False, index=True)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False)
    submission_type: Mapped[str] = mapped_column(String(32), nullable=False)  # RECEIPT / NOTIFICATION / OFFER
    customer_state: Mapped[str] = mapped_column(String(32), nullable=False)
    probe_area_id: Mapped[str | None] = mapped_column(ForeignKey("probes.probe_id"))
    image_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    image_dhash: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    raw_staging_path: Mapped[str | None] = mapped_column(String(500))
    raw_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    redacted_artifact_path: Mapped[str | None] = mapped_column(String(500))
    pii_tags_redacted_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    extracted_fields_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    qa_status: Mapped[str] = mapped_column(String(24), default="VALIDATED", nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
