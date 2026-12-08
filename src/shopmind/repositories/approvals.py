"""待审批动作的持久化：数据库优先，无 DATABASE_URL 时退回进程内存储。

退回内存只是为了本地演示和测试能跑通；生产环境始终走 PostgreSQL。
"""

from datetime import UTC, datetime
from threading import Lock
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.db.models import ApprovalRecord

# 无数据库时的演示存储；Key 为审批单号
_MEMORY: dict[str, dict[str, Any]] = {}
_LOCK = Lock()

_DECIDED_STATUSES = {"approved", "rejected", "executed", "failed"}


def _to_dict(row: ApprovalRecord) -> dict[str, Any]:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "session_id": row.session_id,
        "action": row.action,
        "payload": dict(row.payload or {}),
        "status": row.status,
        "result": dict(row.result) if row.result else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "decided_at": row.decided_at.isoformat() if row.decided_at else None,
    }


class ApprovalRepository:
    def __init__(self, session: AsyncSession | None) -> None:
        self._session = session

    @staticmethod
    def new_id() -> str:
        return f"AP-{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid4().hex[:6].upper()}"

    async def create(
        self,
        *,
        user_id: str,
        session_id: str,
        action: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        approval_id = self.new_id()
        now = datetime.now(UTC)
        if self._session is None:
            record = {
                "id": approval_id,
                "user_id": user_id,
                "session_id": session_id,
                "action": action,
                "payload": dict(payload),
                "status": "pending",
                "result": None,
                "created_at": now.isoformat(),
                "decided_at": None,
            }
            with _LOCK:
                _MEMORY[approval_id] = record
            return dict(record)

        row = ApprovalRecord(
            id=approval_id,
            user_id=user_id,
            session_id=session_id,
            action=action,
            payload=dict(payload),
            status="pending",
            result=None,
            created_at=now,
        )
        self._session.add(row)
        await self._session.commit()
        return _to_dict(row)

    async def get(self, approval_id: str) -> dict[str, Any] | None:
        if self._session is None:
            with _LOCK:
                record = _MEMORY.get(approval_id)
                return dict(record) if record else None
        row = await self._session.get(ApprovalRecord, approval_id)
        return _to_dict(row) if row is not None else None

    async def list(
        self, user_id: str, *, status: str = "pending"
    ) -> list[dict[str, Any]]:
        if self._session is None:
            with _LOCK:
                records = [
                    dict(record)
                    for record in _MEMORY.values()
                    if record["user_id"] == user_id and record["status"] == status
                ]
            return sorted(records, key=lambda item: item["created_at"] or "", reverse=True)

        rows = await self._session.scalars(
            select(ApprovalRecord)
            .where(
                ApprovalRecord.user_id == user_id,
                ApprovalRecord.status == status,
            )
            .order_by(ApprovalRecord.created_at.desc())
        )
        return [_to_dict(row) for row in rows.all()]

    async def set_status(
        self,
        approval_id: str,
        status: str,
        *,
        result: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        now = datetime.now(UTC)
        if self._session is None:
            with _LOCK:
                record = _MEMORY.get(approval_id)
                if record is None:
                    return None
                record["status"] = status
                record["result"] = result
                if status in _DECIDED_STATUSES:
                    record["decided_at"] = now.isoformat()
                return dict(record)

        row = await self._session.get(ApprovalRecord, approval_id)
        if row is None:
            return None
        row.status = status
        row.result = result
        if status in _DECIDED_STATUSES:
            row.decided_at = now
        await self._session.commit()
        return _to_dict(row)


__all__ = ["ApprovalRepository"]
