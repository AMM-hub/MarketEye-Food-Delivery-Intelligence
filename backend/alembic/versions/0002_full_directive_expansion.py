"""Full Directive v2 expansion tables: social_ad_creatives, forecast_records, report_deliveries.

Revision ID: 0002_full_directive_expansion
Revises: 0001_initial_market_eye
Create Date: 2026-12-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

from app.models.base import Base

revision = "0002_full_directive_expansion"
down_revision = "0001_initial_market_eye"
branch_labels = None
depends_on = None

_NEW_TABLES = ("social_ad_creatives", "forecast_records", "report_deliveries")


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    for tbl_name in _NEW_TABLES:
        if tbl_name not in existing and tbl_name in Base.metadata.tables:
            Base.metadata.tables[tbl_name].create(bind=bind, checkfirst=True)

    if bind.dialect.name == "postgresql":
        op.execute(text("""
            DROP TRIGGER IF EXISTS trg_immutable_report_deliveries ON report_deliveries;
            CREATE TRIGGER trg_immutable_report_deliveries
            BEFORE UPDATE OR DELETE ON report_deliveries
            FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();
        """))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(text("DROP TRIGGER IF EXISTS trg_immutable_report_deliveries ON report_deliveries;"))
    for tbl_name in reversed(_NEW_TABLES):
        if tbl_name in Base.metadata.tables:
            Base.metadata.tables[tbl_name].drop(bind=bind, checkfirst=True)
