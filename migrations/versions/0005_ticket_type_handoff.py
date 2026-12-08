"""tickets.type 支持 handoff 人工转接

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-08

"""

from collections.abc import Sequence

from alembic import context, op
from sqlalchemy import inspect

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _tickets_exists() -> bool:
    """全新库还没有 tickets（由 seed 的 create_all 建表），此时跳过约束变更。"""
    if context.is_offline_mode():
        return True
    return "tickets" in inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    if not _tickets_exists():
        return
    op.drop_constraint("tickets_type_check", "tickets", type_="check")
    op.create_check_constraint(
        "tickets_type_check",
        "tickets",
        "type IN ('refund', 'exchange', 'complaint', 'handoff')",
    )


def downgrade() -> None:
    if not _tickets_exists():
        return
    op.drop_constraint("tickets_type_check", "tickets", type_="check")
    op.create_check_constraint(
        "tickets_type_check",
        "tickets",
        "type IN ('refund', 'exchange', 'complaint')",
    )
