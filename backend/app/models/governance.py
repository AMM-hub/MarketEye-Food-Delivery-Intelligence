"""Governance, Multi-Mode tenanting, KIQ, Source Approval Records, Evidence & Audit models."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class Tenant(Base, TimestampMixin):
    """Multi-Mode tenant workspace (Mode A, Mode B, or Mode C)."""

    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    operating_mode: Mapped[str] = mapped_column(String(16), nullable=False)  # MODE_A/B/C
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class User(Base, TimestampMixin):
    """Platform RBAC user bound to a tenant workspace."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    allowed_modes_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class KIQ(Base, TimestampMixin):
    """Key Intelligence Question driving module outputs and quarterly usefulness tracking."""

    __tablename__ = "kiqs"

    kiq_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    operating_modes_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    question_en: Mapped[str] = mapped_column(Text, nullable=False)
    question_ar: Mapped[str] = mapped_column(Text, nullable=False)
    decision_informed: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(160), default="Unassigned", nullable=False)
    owner_role: Mapped[str] = mapped_column(String(160), nullable=False)
    cadence: Mapped[str] = mapped_column(String(64), nullable=False)
    fed_by_modules_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    source_tiers_json: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    success_measure: Mapped[str] = mapped_column(Text, nullable=False)
    in_mvp: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    last_answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EvidenceSource(Base, TimestampMixin):
    """Registered data source across Tiers 1-4."""

    __tablename__ = "evidence_sources"

    source_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    tier: Mapped[int] = mapped_column(Integer, nullable=False)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    api_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    commercial_reuse: Mapped[str] = mapped_column(String(120), nullable=False)
    update_frequency: Mapped[str] = mapped_column(String(80), nullable=False)
    base_reliability: Mapped[str] = mapped_column(String(2), nullable=False)  # A..F
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    endpoint_or_ref: Mapped[str] = mapped_column(String(500), default="", nullable=False)


class SourceApprovalRecord(Base, TimestampMixin):
    """Mandatory Source Approval Gate record blocking unapproved connectors."""

    __tablename__ = "source_approval_records"

    sar_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_sources.source_id"), unique=True, nullable=False
    )
    legal_basis: Mapped[str] = mapped_column(Text, nullable=False)
    terms_reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    permitted_uses: Mapped[str] = mapped_column(Text, nullable=False)
    prohibitions: Mapped[str] = mapped_column(Text, nullable=False)
    personal_data_involved: Mapped[str] = mapped_column(Text, nullable=False)
    retention_days: Mapped[int | None] = mapped_column(Integer)
    refresh_rate: Mapped[str] = mapped_column(String(80), nullable=False)
    cost_model: Mapped[str] = mapped_column(String(120), nullable=False)
    reliability_rating: Mapped[str] = mapped_column(String(8), nullable=False)
    business_owner_role: Mapped[str] = mapped_column(String(160), nullable=False)
    kiqs_served_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    consecutive_error_months: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class SourceRating(Base, TimestampMixin):
    """Admiralty reliability & credibility log for sources/observations."""

    __tablename__ = "source_ratings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.source_id"), nullable=False)
    reliability: Mapped[str] = mapped_column(String(2), nullable=False)  # A..F
    credibility: Mapped[int] = mapped_column(Integer, nullable=False)   # 1..6
    confidence_label: Mapped[str] = mapped_column(String(16), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)


class EvidenceRecord(Base):
    """Immutable provenance record backing every factual claim or observation."""

    __tablename__ = "evidence_records"

    evidence_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_sources.source_id"), nullable=False, index=True
    )
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    source_url_or_ref: Mapped[str] = mapped_column(String(600), nullable=False)
    original_observation: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collection_method: Mapped[str] = mapped_column(String(80), nullable=False)
    stored_artifact_uri: Mapped[str | None] = mapped_column(String(500))
    extracted_content_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reliability: Mapped[str] = mapped_column(String(2), nullable=False)
    credibility: Mapped[int] = mapped_column(Integer, nullable=False)
    admiralty_code: Mapped[str] = mapped_column(String(4), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    information_class: Mapped[str] = mapped_column(String(24), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    syndication_group_id: Mapped[str | None] = mapped_column(String(64), index=True)
    related_entity_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    decays_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CollectionJob(Base, TimestampMixin):
    """Configured scheduled pipeline job tied to an approved source."""

    __tablename__ = "collection_jobs"

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.source_id"), nullable=False)
    job_name: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    schedule_cron: Mapped[str] = mapped_column(String(64), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CollectionRun(Base):
    """Explicit collection execution log; failures never become 'no change'."""

    __tablename__ = "collection_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    job_id: Mapped[str] = mapped_column(ForeignKey("collection_jobs.job_id"), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.source_id"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    run_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    error_class: Mapped[str | None] = mapped_column(String(120))
    error_message: Mapped[str | None] = mapped_column(Text)
    records_ingested: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    changes_detected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class HistoricalSnapshot(Base):
    """Append-only raw/normalized payload hash archive enabling past-date market reconstruction."""

    __tablename__ = "historical_snapshots"

    snapshot_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.source_id"), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class DetectedChange(Base):
    """Immutable change event produced by comparing consecutive snapshots."""

    __tablename__ = "detected_changes"

    change_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    change_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(120), nullable=False)
    previous_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    source_id: Mapped[str] = mapped_column(ForeignKey("evidence_sources.source_id"), nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class IntelligenceSignal(Base, TimestampMixin):
    """Explainable alert surfaced to decision-makers with disproof criteria."""

    __tablename__ = "intelligence_signals"

    signal_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    kiq_id: Mapped[str] = mapped_column(ForeignKey("kiqs.kiq_id"), nullable=False, index=True)
    module_id: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # HIGH/MEDIUM/LOW
    title_en: Mapped[str] = mapped_column(String(300), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(300), nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    summary_ar: Mapped[str] = mapped_column(Text, nullable=False)
    why_it_fired: Mapped[str] = mapped_column(Text, nullable=False)
    what_would_disprove: Mapped[str] = mapped_column(Text, nullable=False)
    information_class: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    novelty_score: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)


class AlertFeedback(Base):
    """Decision tracking log recording Acted on / Noted / Not useful per alert."""

    __tablename__ = "alert_feedback"

    feedback_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    signal_id: Mapped[str] = mapped_column(ForeignKey("intelligence_signals.signal_id"), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    feedback_type: Mapped[str] = mapped_column(String(24), nullable=False)  # Acted on / Noted / Not useful
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLog(Base):
    """Hash-chained append-only audit trail."""

    __tablename__ = "audit_logs"
    __table_args__ = (UniqueConstraint("seq_no", name="uq_audit_logs_seq_no"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    seq_no: Mapped[int] = mapped_column(Integer, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(120), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
