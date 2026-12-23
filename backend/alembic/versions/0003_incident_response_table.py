"""Add incident_records table for PDPL 72-hour breach notification tracking.

Revision ID: 0003_incident_response_table
Revises: 0002_full_directive_expansion
Create Date: 2026-12-12
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import Base

revision = "0003_incident_response_table"
down_revision = "0002_full_directive_expansion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    if "incident_records" not in existing and "incident_records" in Base.metadata.tables:
        Base.metadata.tables["incident_records"].create(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    if "incident_records" in Base.metadata.tables:
        Base.metadata.tables["incident_records"].drop(bind=bind, checkfirst=True)
