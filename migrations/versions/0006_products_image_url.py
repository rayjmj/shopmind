"""products.image_url

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-08

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy import inspect

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _table_exists() -> bool:
    if context.is_offline_mode():
        return True
    return "products" in inspect(op.get_bind()).get_table_names()


def _columns() -> set[str]:
    if context.is_offline_mode():
        return set()
    inspector = inspect(op.get_bind())
    if "products" not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns("products")}


def upgrade() -> None:
    # 业务表由 seed 的 create_all 建表；全新库执行迁移时可能还没有 products
    if not _table_exists():
        return
    if "image_url" in _columns():
        return
    op.add_column(
        "products",
        sa.Column("image_url", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    if "image_url" not in _columns():
        return
    op.drop_column("products", "image_url")
