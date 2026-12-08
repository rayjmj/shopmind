"""add role and customer_id to app_users

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "app_users",
        sa.Column("role", sa.String(length=32), nullable=False, server_default="customer"),
    )
    op.add_column(
        "app_users",
        sa.Column("customer_id", sa.String(length=64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("app_users", "customer_id")
    op.drop_column("app_users", "role")
