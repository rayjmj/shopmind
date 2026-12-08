"""把 IdP 身份映射到业务客户：email → 旧版 users 表。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.db.models import CustomerRecord
from shopmind.schemas import UserInfo


async def resolve_customer_profile(
    session: AsyncSession, user: UserInfo
) -> UserInfo:
    """IdP 只提供身份；角色与客户 ID 以业务库为准。"""
    if not user.email:
        return user
    customer = await session.scalar(
        select(CustomerRecord).where(CustomerRecord.email == user.email)
    )
    if customer is None:
        return user
    return user.model_copy(
        update={
            "role": customer.role,
            "customer_id": customer.id,
        }
    )
