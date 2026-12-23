"""Set persisted users.mfa_enabled to False to match the unimplemented MFA default.

Revision ID: 0005_login_mfa_default_false
Revises: 0004_custodian_disclosure
Create Date: 2026-12-20
"""

from alembic import op
import sqlalchemy as sa

revision = "0005_login_mfa_default_false"
down_revision = "0004_custodian_disclosure"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "users" not in set(inspector.get_table_names()):
        return

    users_table = sa.table("users", sa.column("mfa_enabled", sa.Boolean))
    op.execute(
        users_table.update()
        .where(users_table.c.mfa_enabled.is_(True))
        .values(mfa_enabled=False)
    )


def downgrade() -> None:
    # Intentionally a no-op: do not re-enable unimplemented MFA flags on downgrade.
    pass
