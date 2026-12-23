"""Initial MARKET EYE Phase 1-2 MVP schema with PostgreSQL extensions & immutability triggers.

Revision ID: 0001_initial_market_eye
Revises: None
Create Date: 2026-12-12
"""

from alembic import op
from sqlalchemy import text

from app.models.base import Base

revision = "0001_initial_market_eye"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        op.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        op.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        # Append-only immutability enforcement for historical & evidence tables
        op.execute(text("""
            CREATE OR REPLACE FUNCTION prevent_append_only_mutation()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'Table % is append-only; history and evidence cannot be overwritten.', TG_TABLE_NAME;
            END;
            $$ LANGUAGE plpgsql;
        """))
        for tbl in (
            "evidence_records",
            "historical_snapshots",
            "basket_observations",
            "fee_observations",
            "detected_changes",
            "audit_logs",
        ):
            op.execute(text(f"""
                DROP TRIGGER IF EXISTS trg_immutable_{tbl} ON {tbl};
                CREATE TRIGGER trg_immutable_{tbl}
                BEFORE UPDATE OR DELETE ON {tbl}
                FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();
            """))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for tbl in (
            "evidence_records",
            "historical_snapshots",
            "basket_observations",
            "fee_observations",
            "detected_changes",
            "audit_logs",
        ):
            op.execute(text(f"DROP TRIGGER IF EXISTS trg_immutable_{tbl} ON {tbl}"))
        op.execute(text("DROP FUNCTION IF EXISTS prevent_append_only_mutation()"))
    Base.metadata.drop_all(bind=bind)
