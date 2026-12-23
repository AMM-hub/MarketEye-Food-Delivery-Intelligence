"""AI Intelligence Reports, Agent Runs & Gated Order Estimation models."""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class IntelligenceReport(Base):
    """Generated Daily / Weekly / Monthly / Quarterly report passing Citation Validator."""

    __tablename__ = "intelligence_reports"

    report_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)  # DAILY / WEEKLY
    period_label: Mapped[str] = mapped_column(String(64), nullable=False)
    title_en: Mapped[str] = mapped_column(String(240), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(240), nullable=False)
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    validator_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    validator_errors_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AgentRun(Base):
    """Execution & provenance log for Stage 1+ AI agents."""

    __tablename__ = "agent_runs"

    agent_run_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    agent_name: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    validator_status: Mapped[str] = mapped_column(String(24), nullable=False)  # PASSED / REJECTED
    citation_errors_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EstimationModel(Base, TimestampMixin):
    """Versioned M14 order-estimation model metadata (Phase 6)."""

    __tablename__ = "estimation_models"

    model_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    categories_covered: Mapped[int] = mapped_column(Integer, nullable=False)
    min_weeks_history: Mapped[int] = mapped_column(Integer, nullable=False)
    heldout_80ci_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class OrderEstimate(Base):
    """M14 order volume estimate; strictly gated on Directive v2 validation thresholds."""

    __tablename__ = "order_estimates"

    estimate_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_id: Mapped[str | None] = mapped_column(ForeignKey("estimation_models.model_id"))
    status: Mapped[str] = mapped_column(String(24), nullable=False)  # PUBLISHED / Unavailable
    range_low: Mapped[int | None] = mapped_column(Integer)
    range_high: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    assumptions_note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
