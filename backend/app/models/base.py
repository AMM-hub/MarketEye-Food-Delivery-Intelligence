"""SQLAlchemy 2.0 declarative bases separating Main Intelligence DB from Custodian Enclave."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    """Return canonical UUID4 string identifier."""
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    """Primary MARKET EYE intelligence database base."""


class CustodianBase(DeclarativeBase):
    """Physically isolated Independent Merchant Custodian database base."""


class TimestampMixin:
    """Created/updated UTC audit timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
