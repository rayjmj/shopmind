"""人工客服兜底：当前是演示工单，写入 tickets 表但不接真实坐席。"""

from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.api.deps import current_user, db_session
from shopmind.db.models import TicketRecord
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import (
    SupportHandoffRequest,
    SupportHandoffResponse,
    UserInfo,
)

router = APIRouter(prefix="/support", tags=["support"])


@router.post("/handoff", response_model=SupportHandoffResponse)
async def handoff(
    req: SupportHandoffRequest,
    user: Annotated[UserInfo, Depends(current_user)],
    session: Annotated[AsyncSession | None, Depends(db_session)],
) -> SupportHandoffResponse:
    if req.order_id and user.customer_id:
        order = await OrderRepository(session).get_order(
            req.order_id, user.customer_id
        )
        if order is None:
            raise HTTPException(
                status_code=404, detail="订单不存在或不属于当前账号"
            )

    ticket_id = f"HD-{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid4().hex[:4].upper()}"
    # 没有业务客户 ID（匿名/未映射）时不写库，避免 tickets.user_id 外键失败
    if session is not None and user.customer_id:
        session.add(
            TicketRecord(
                id=ticket_id,
                user_id=user.customer_id,
                order_id=req.order_id,
                type="handoff",
                reason=req.reason,
                status="queued",
                created_at=datetime.now(UTC),
            )
        )
        await session.commit()

    return SupportHandoffResponse(
        ticket_id=ticket_id,
        status="queued",
        queue_position=3,
        message="已进入人工队列（演示环境），客服稍后会联系你。",
    )
