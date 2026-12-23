"""Platform registry and M19 Platform Strategy & Economics models."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class Platform(Base, TimestampMixin):
    """Maintained Bahrain/GCC platform registry (never hardcoded to 3 apps)."""

    __tablename__ = "platforms"

    platform_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(120), nullable=False)
    parent_company: Mapped[str] = mapped_column(String(200), nullable=False)
    parent_group_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # e.g., GRP-DUNEGROUP
    listing_status: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    verticals_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    in_mvp_probes: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    first_evidence_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_evidence_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class PlatformRegistryEvent(Base):
    """Status transitions (announced -> pilot -> live -> exiting -> exited) under KIQ-09."""

    __tablename__ = "platform_registry_events"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    previous_status: Mapped[str | None] = mapped_column(String(32))
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    summary_ar: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SubscriptionPlan(Base, TimestampMixin):
    """Platform loyalty/delivery subscription tiers tracked weekly under M19."""

    __tablename__ = "subscription_plans"

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    plan_name: Mapped[str] = mapped_column(String(120), nullable=False)
    monthly_price_bhd: Mapped[float | None] = mapped_column(Numeric(10, 3))
    benefits_summary: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_notes: Mapped[str] = mapped_column(Text, nullable=False)
    trial_offer: Mapped[str | None] = mapped_column(String(200))
    information_class: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class MerchantProgram(Base, TimestampMixin):
    """Platform commission relief, founding vendor, fleet & bank partnerships (KIQ-05)."""

    __tablename__ = "merchant_programs"

    program_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # COMMISSION_RELIEF / PAYMENT_PARTNERSHIP / FLEET_GUARANTEE
    title_en: Mapped[str] = mapped_column(String(240), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(240), nullable=False)
    terms_summary: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility: Mapped[str] = mapped_column(String(240), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    information_class: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class CorporateDisclosure(Base, TimestampMixin):
    """Official financial exchange figures tagged strictly with GROUP / GCC_REGION / COUNTRY scope."""

    __tablename__ = "corporate_disclosures"

    disclosure_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(64), nullable=False)
    period_label: Mapped[str] = mapped_column(String(32), nullable=False)  # e.g., Q2 2026
    scope_level: Mapped[str] = mapped_column(String(24), nullable=False)   # GROUP / GCC_REGION / COUNTRY
    bahrain_broken_out: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(120), nullable=False)
    metric_value: Mapped[str] = mapped_column(String(120), nullable=False)
    scope_caveat: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class RegulatoryEvent(Base, TimestampMixin):
    """Bahrain & GCC regulatory developments impacting fees, commissions, and licensing."""

    __tablename__ = "regulatory_events"

    reg_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    country_code: Mapped[str] = mapped_column(String(4), nullable=False, index=True)
    authority: Mapped[str] = mapped_column(String(160), nullable=False)
    instrument_ref: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # ENACTED / PROPOSED / ACTIVE_REGIME
    summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    summary_ar: Mapped[str] = mapped_column(Text, nullable=False)
    published_date: Mapped[date] = mapped_column(Date, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class EventCalendar(Base):
    """External shocks, Bahrain holidays & Ramadan slot overrides (SRC-022)."""

    __tablename__ = "event_calendar"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)  # RAMADAN / EID / SHOCK / HOLIDAY
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(160), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    slot_regime_override: Mapped[str | None] = mapped_column(String(32))  # e.g., RAMADAN
    is_projected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
