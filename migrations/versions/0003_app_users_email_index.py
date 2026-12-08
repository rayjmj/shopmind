"""app_users.email 不要求全局唯一

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-08

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_app_users_email", "app_users", type_="unique")
    op.create_index("ix_app_users_email", "app_users", ["email"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_app_users_email", table_name="app_users")
    op.create_unique_constraint("uq_app_users_email", "app_users", ["email"])
