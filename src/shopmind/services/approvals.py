"""审批用例：Agent 只提出动作，用户确认后才真正落库。

- 审批单与用户绑定，跨用户决策按 404 处理。
- 已处理的审批单不可重复执行，保证「确认一次只产生一张工单」。
"""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.core.exceptions import AppError, NotFoundError
from shopmind.db.models import TicketRecord
from shopmind.repositories.approvals import ApprovalRepository
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import PendingAction, UserInfo

_SUPPORTED_ACTIONS = {"create_after_sale_ticket", "escalate_to_human"}


def _ticket_id(prefix: str) -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    return f"{prefix}-{stamp}-{uuid4().hex[:4].upper()}"


class ApprovalService:
    def __init__(self, session: AsyncSession | None) -> None:
        self._session = session
        self._repository = ApprovalRepository(session)

    async def create_pending(
        self,
        *,
        user: UserInfo,
        session_id: str,
        pending: PendingAction,
    ) -> PendingAction:
        """为 Agent 返回的待审批动作创建审批单，并回填审批单号。"""
        if pending.action not in _SUPPORTED_ACTIONS:
            # 不支持的动作不落审批单，避免前端拿到无法执行的按钮
            return pending
        record = await self._repository.create(
            user_id=user.sub,
            session_id=session_id,
            action=pending.action,
            payload=pending.payload,
        )
        return pending.model_copy(update={"id": record["id"]})

    async def list_pending(self, user: UserInfo) -> list[dict[str, Any]]:
        return await self._repository.list(user.sub, status="pending")

    async def decide(
        self,
        approval_id: str,
        *,
        user: UserInfo,
        decision: str,
    ) -> dict[str, Any]:
        record = await self._repository.get(approval_id)
        if record is None or record["user_id"] != user.sub:
            raise NotFoundError("待审批动作不存在")

        if record["status"] != "pending":
            raise AppError(f"该动作已处理（{record['status']}），不能重复执行")
        if decision not in {"approve", "reject"}:
            raise AppError(f"不支持的决策：{decision}")

        if decision == "reject":
            updated = await self._repository.set_status(
                approval_id, "rejected", result={"message": "用户已拒绝该动作"}
            )
            assert updated is not None
            return updated

        await self._repository.set_status(approval_id, "approved")
        try:
            outcome = await self._execute(record, user)
        except AppError as exc:
            await self._repository.set_status(
                approval_id, "failed", result={"message": str(exc)}
            )
            raise
        except Exception:
            await self._repository.set_status(
                approval_id, "failed", result={"message": "执行失败，请稍后重试"}
            )
            raise

        updated = await self._repository.set_status(
            approval_id, "executed", result=outcome
        )
        assert updated is not None
        return updated

    async def _execute(
        self, record: dict[str, Any], user: UserInfo
    ) -> dict[str, Any]:
        if not user.customer_id:
            raise AppError("当前账号未绑定业务客户 ID，无法执行该动作")

        action = record["action"]
        payload = record.get("payload") or {}
        reason = str(payload.get("reason") or "用户确认的售后请求")
        order_id = payload.get("order_id")
        order_id = str(order_id) if order_id else None

        if order_id:
            order = await OrderRepository(self._session).get_order(
                order_id, user.customer_id
            )
            if order is None:
                raise AppError("订单不存在或不属于当前账号")

        if action == "create_after_sale_ticket":
            ticket_id = _ticket_id("T")
            ticket_type = "refund"
            message = "售后工单已创建，客服会尽快处理。"
        elif action == "escalate_to_human":
            ticket_id = _ticket_id("HD")
            ticket_type = "handoff"
            message = "已进入人工队列，客服稍后会联系你。"
        else:  # pragma: no cover - create_pending 已拦截
            raise AppError(f"不支持的审批动作：{action}")

        if self._session is not None:
            self._session.add(
                TicketRecord(
                    id=ticket_id,
                    user_id=user.customer_id,
                    order_id=order_id,
                    type=ticket_type,
                    reason=reason,
                    status="queued",
                    created_at=datetime.now(UTC),
                )
            )
            await self._session.commit()

        return {
            "ticket_id": ticket_id,
            "status": "queued",
            "type": ticket_type,
            "order_id": order_id,
            "message": message,
        }


__all__ = ["ApprovalService"]
