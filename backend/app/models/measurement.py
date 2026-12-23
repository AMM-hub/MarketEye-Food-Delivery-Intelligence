"""Probes, time slots, baskets, append-only observations, fees & promotions models."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_uuid, utc_now


class Probe(Base, TimestampMixin):
    """Fixed public/commercial delivery address anchor (immutable for >=12 months)."""

    __tablename__ = "probes"

    probe_id: Mapped[str] = mapped_column(String(24), primary_key=True)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    area_name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    area_name_ar: Mapped[str] = mapped_column(String(120), nullable=False)
    governorate: Mapped[str] = mapped_column(String(64), nullable=False)
    block_no: Mapped[int] = mapped_column(Integer, nullable=False)
    landmark_anchor: Mapped[str] = mapped_column(String(240), nullable=False)
    density_tier: Mapped[str] = mapped_column(String(32), nullable=False)  # HIGH_DENSITY / CONTROL / EXPANSION
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    active_from: Mapped[date] = mapped_column(Date, nullable=False)
    retired_at: Mapped[date | None] = mapped_column(Date)


class TimeSlot(Base):
    """Fixed standard and Ramadan measurement time slots (Asia/Bahrain UTC+03:00)."""

    __tablename__ = "time_slots"

    slot_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    regime: Mapped[str] = mapped_column(String(24), nullable=False)  # STANDARD / RAMADAN
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(100), nullable=False)
    days_spec: Mapped[str] = mapped_column(String(80), nullable=False)
    local_time_ast: Mapped[str] = mapped_column(String(16), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)


class Basket(Base, TimestampMixin):
    """Standardized same-restaurant or category basket definition."""

    __tablename__ = "baskets"

    basket_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    basket_type: Mapped[str] = mapped_column(String(24), nullable=False)  # SAME_RESTAURANT / CATEGORY
    category: Mapped[str] = mapped_column(String(48), nullable=False)     # Burgers / Coffee
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    candidate_chains_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    specification: Mapped[str] = mapped_column(Text, nullable=False)


class BasketItem(Base):
    """Individual item component inside a standard basket."""

    __tablename__ = "basket_items"

    item_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    basket_id: Mapped[str] = mapped_column(ForeignKey("baskets.basket_id"), nullable=False, index=True)
    item_name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    item_name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    size_spec: Mapped[str] = mapped_column(String(100), nullable=False)


class BasketObservation(Base):
    """Append-only basket observation strictly tied to probe, slot, state & evidence."""

    __tablename__ = "basket_observations"

    observation_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    probe_id: Mapped[str] = mapped_column(ForeignKey("probes.probe_id"), nullable=False, index=True)
    slot_id: Mapped[str] = mapped_column(ForeignKey("time_slots.slot_id"), nullable=False, index=True)
    basket_id: Mapped[str] = mapped_column(ForeignKey("baskets.basket_id"), nullable=False, index=True)
    customer_state: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    item_subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    item_discounts: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    service_fee: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    small_order_fee: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    minimum_order: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    total_payable: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    cashback_earned_bhd: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    effective_net_payable: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)

    promised_delivery_mins: Mapped[int | None] = mapped_column(Integer)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    unavailability_reason: Mapped[str | None] = mapped_column(String(64))
    collection_status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class FeeObservation(Base):
    """Append-only platform fee & delivery promise observation."""

    __tablename__ = "fee_observations"

    fee_obs_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    country_code: Mapped[str] = mapped_column(String(4), default="BH", nullable=False)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    probe_id: Mapped[str] = mapped_column(ForeignKey("probes.probe_id"), nullable=False)
    slot_id: Mapped[str] = mapped_column(ForeignKey("time_slots.slot_id"), nullable=False)
    customer_state: Mapped[str] = mapped_column(String(32), nullable=False)
    delivery_fee_bhd: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    service_fee_bhd: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    small_order_fee_bhd: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    minimum_order_bhd: Mapped[Decimal] = mapped_column(Numeric(10, 3), default=Decimal("0.000"), nullable=False)
    promised_mins: Mapped[int | None] = mapped_column(Integer)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)


class Promotion(Base, TimestampMixin):
    """Classified promotional offer (funding recorded only when explicitly disclosed)."""

    __tablename__ = "promotions"

    promo_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False, index=True)
    brand_id: Mapped[str | None] = mapped_column(ForeignKey("restaurant_brands.brand_id"))
    title_en: Mapped[str] = mapped_column(String(240), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    promo_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    discount_value_text: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    promo_code: Mapped[str | None] = mapped_column(String(64))
    funding_source: Mapped[str] = mapped_column(String(24), default="UNDISCLOSED", nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    information_class: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_id: Mapped[str] = mapped_column(ForeignKey("evidence_records.evidence_id"), nullable=False)


class Campaign(Base, TimestampMixin):
    """Grouped competitor campaign timeline record."""

    __tablename__ = "campaigns"

    campaign_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    platform_id: Mapped[str] = mapped_column(ForeignKey("platforms.platform_id"), nullable=False)
    campaign_title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    evidence_ids_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
