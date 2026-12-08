"""订单路由：按当前客户做 ACL，绝不接受前端传入的 customer_id。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.api.deps import current_user, db_session
from shopmind.core.exceptions import AuthenticationError
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import Order, UserInfo

router = APIRouter(tags=["orders"])


def _customer_id(user: UserInfo) -> str:
    if not user.customer_id:
        raise AuthenticationError("请先登录并绑定客户账号")
    return user.customer_id


@router.get("/orders", response_model=list[Order])
async def list_orders(
    user: Annotated[UserInfo, Depends(current_user)],
    session: Annotated[AsyncSession | None, Depends(db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Order]:
    repository = OrderRepository(session)
    rows = await repository.list_orders(_customer_id(user), limit=limit)
    orders: list[Order] = []
    for row in rows:
        row["shipment"] = await repository.get_shipment(row["id"])
        orders.append(Order.model_validate(row))
    return orders


@router.get("/orders/{order_id}", response_model=Order)
async def get_order(
    order_id: str,
    user: Annotated[UserInfo, Depends(current_user)],
    session: Annotated[AsyncSession | None, Depends(db_session)],
) -> Order:
    repository = OrderRepository(session)
    row = await repository.get_order(order_id, _customer_id(user))
    if row is None:
        raise HTTPException(status_code=404, detail="订单不存在或不属于当前账号")
    row["shipment"] = await repository.get_shipment(order_id)
    return Order.model_validate(row)
