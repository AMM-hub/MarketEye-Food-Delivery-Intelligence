"""Physically isolated Independent Merchant Custodian enclave models + client-side aggregates."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CustodianBase, TimestampMixin, new_uuid, utc_now


class CustodianMerchant(CustodianBase, TimestampMixin):
    """Contributing restaurant linked to its parent Commercial Registry (CR) group inside the enclave."""

    __tablename__ = "custodian_merchants"

    merchant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    parent_cr_group_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    brand_name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    governorate: Mapped[str] = mapped_column(String(64), nullable=False)
    connector_type: Mapped[str] = mapped_column(String(48), nullable=False)  # POS_CLOUD_A / POS_BRIDGE_B / STATEMENT
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)


class CustodianRawOrder(CustodianBase):
    """Weekly historical merchant channel ground truth (zero consumer PII)."""

    __tablename__ = "custodian_raw_orders"

    record_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    merchant_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    parent_cr_group_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    platform_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    weekly_orders: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_sales_bhd: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    net_payout_bhd: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CustodianAccessLog(CustodianBase):
    """Audited access ledger inside the Custodian enclave reviewed monthly."""

    __tablename__ = "custodian_access_log"

    log_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    purpose: Mapped[str] = mapped_column(String(200), nullable=False)
    cells_evaluated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cells_suppressed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MerchantAggregate(Base):
    """Client-side anonymized benchmark output passing Law 31/2018 safeguards."""

    __tablename__ = "merchant_aggregates"

    aggregate_id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    contributor_group_count: Mapped[int] = mapped_column(Integer, nullable=False)  # always >= 5
    max_contributor_share: Mapped[float] = mapped_column(nullable=False)           # always <= 0.35
    median_weekly_orders: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    p25_weekly_orders: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    p75_weekly_orders: Mapped[int | None] = mapped_column(Integer, nullable=True, default=None)
    avg_net_payout_ratio: Mapped[float | None] = mapped_column(nullable=True, default=None)
    distribution_released: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    median_weekly_orders_band: Mapped[str | None] = mapped_column(String(32), nullable=True)
    p25_weekly_orders_band: Mapped[str | None] = mapped_column(String(32), nullable=True)
    p75_weekly_orders_band: Mapped[str | None] = mapped_column(String(32), nullable=True)
    avg_net_payout_pct_rounded: Mapped[int | None] = mapped_column(Integer, nullable=True)
    suppression_note: Mapped[str | None] = mapped_column(String(160), nullable=True)
    released_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
