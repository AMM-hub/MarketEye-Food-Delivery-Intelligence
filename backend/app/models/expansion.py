"""Expansion & Advanced Tier ORM models: M07 Social Ads, M18 Forecasts & Report Deliveries."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class SocialAdCreative(Base, TimestampMixin):
    """M07 Official Ad Library creative record; never claims budgets/impressions unless disclosed."""

    __tablename__ = "social_ad_creatives"

    ad_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    source_library: Mapped[str] = mapped_column(String(48), nullable=False)
    advertiser_name: Mapped[str] = mapped_column(String(200), nullable=False)
    creative_text_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    creative_text_ar: Mapped[str] = mapped_column(Text, default="", nullable=False)
    detected_promo_type: Mapped[str] = mapped_column(String(48), nullable=False)
    detected_promo_code: Mapped[str | None] = mapped_column(String(64))
    funding_source: Mapped[str] = mapped_column(String(24), default="UNDISCLOSED", nullable=False)
    budget_disclosed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    impressions_disclosed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    targeting_disclosed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    started_at: Mapped[date | None] = mapped_column(Date)
    ended_at: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    information_class: Mapped[str] = mapped_column(String(24), default="Observed", nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class ForecastRecord(Base, TimestampMixin):
    """M18 Competitor Behavior Prediction; strictly withheld unless walk-forward back-test passes."""

    __tablename__ = "forecast_records"

    forecast_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    kiq_id: Mapped[str] = mapped_column(String(16), default="KIQ-12", nullable=False)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    statement_en: Mapped[str] = mapped_column(Text, nullable=False)
    statement_ar: Mapped[str] = mapped_column(Text, default="", nullable=False)
    probability: Mapped[float | None] = mapped_column(Float)
    backtest_brier_score: Mapped[float | None] = mapped_column(Float)
    backtest_folds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    backtest_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    information_class: Mapped[str] = mapped_column(String(24), default="Unavailable", nullable=False)
    supporting_evidence_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    disproof_criteria: Mapped[str] = mapped_column(Text, nullable=False)


class ReportDelivery(Base):
    """Append-only delivery audit ledger enforcing WhatsApp Business Platform opt-in rules."""

    __tablename__ = "report_deliveries"

    delivery_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    report_id: Mapped[str] = mapped_column(
        ForeignKey("intelligence_reports.report_id"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    opt_in_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class IncidentRecord(Base, TimestampMixin):
    """PDPL Law No. 30/2018 Incident Response & 72-Hour PDPA Breach Notification Ledger."""

    __tablename__ = "incident_records"

    incident_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    incident_type: Mapped[str] = mapped_column(String(48), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(160), nullable=False)
    personal_data_affected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    pdpa_72h_deadline_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
