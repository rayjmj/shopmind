"""tickets.status 支持人工客服队列

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-08

"""

from collections.abc import Sequence

from alembic import context, op
from sqlalchemy import inspect

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUSES = (
    "pending_approval",
    "approved",
    "rejected",
    "queued",
    "in_progress",
    "resolved",
    "closed",
)


def _tickets_exists() -> bool:
    """全新库还没有 tickets（由 seed 的 create_all 建表），此时跳过约束变更。"""
    if context.is_offline_mode():
        return True
    return "tickets" in inspect(op.get_bind()).get_table_names()


def upgrade() -> None:
    if not _tickets_exists():
        return
    op.drop_constraint("tickets_status_check", "tickets", type_="check")
    op.create_check_constraint(
        "tickets_status_check",
        "tickets",
        "status IN ("
        + ", ".join(f"'{status}'" for status in _STATUSES)
        + ")",
    )


def downgrade() -> None:
    if not _tickets_exists():
        return
    op.drop_constraint("tickets_status_check", "tickets", type_="check")
    op.create_check_constraint(
        "tickets_status_check",
        "tickets",
        "status IN ('pending_approval', 'approved', 'rejected')",
    )
