"""Harden merchant_aggregates for coarse band disclosure and differencing guards.

Revision ID: 0004_custodian_disclosure
Revises: 0003_incident_response_table
Create Date: 2026-12-20
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_custodian_disclosure"
down_revision = "0003_incident_response_table"
branch_labels = None
depends_on = None

_LEGACY_NUMERIC_COLUMNS: tuple[tuple[str, sa.types.TypeEngine], ...] = (
    ("median_weekly_orders", sa.Integer()),
    ("p25_weekly_orders", sa.Integer()),
    ("p75_weekly_orders", sa.Integer()),
    ("avg_net_payout_ratio", sa.Float()),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "merchant_aggregates" not in set(inspector.get_table_names()):
        return

    cols = {col["name"]: col for col in inspector.get_columns("merchant_aggregates")}

    with op.batch_alter_table("merchant_aggregates") as batch_op:
        for col_name, col_type in _LEGACY_NUMERIC_COLUMNS:
            if col_name in cols and not cols[col_name].get("nullable", True):
                batch_op.alter_column(col_name, existing_type=col_type, nullable=True)

        if "distribution_released" not in cols:
            batch_op.add_column(
                sa.Column("distribution_released", sa.Boolean(), nullable=False, server_default=sa.false())
            )
        if "median_weekly_orders_band" not in cols:
            batch_op.add_column(sa.Column("median_weekly_orders_band", sa.String(length=32), nullable=True))
        if "p25_weekly_orders_band" not in cols:
            batch_op.add_column(sa.Column("p25_weekly_orders_band", sa.String(length=32), nullable=True))
        if "p75_weekly_orders_band" not in cols:
            batch_op.add_column(sa.Column("p75_weekly_orders_band", sa.String(length=32), nullable=True))
        if "avg_net_payout_pct_rounded" not in cols:
            batch_op.add_column(sa.Column("avg_net_payout_pct_rounded", sa.Integer(), nullable=True))
        if "suppression_note" not in cols:
            batch_op.add_column(sa.Column("suppression_note", sa.String(length=160), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "merchant_aggregates" not in set(inspector.get_table_names()):
        return

    cols = {col["name"]: col for col in inspector.get_columns("merchant_aggregates")}
    with op.batch_alter_table("merchant_aggregates") as batch_op:
        for col_name in (
            "suppression_note",
            "avg_net_payout_pct_rounded",
            "p75_weekly_orders_band",
            "p25_weekly_orders_band",
            "median_weekly_orders_band",
            "distribution_released",
        ):
            if col_name in cols:
                batch_op.drop_column(col_name)
