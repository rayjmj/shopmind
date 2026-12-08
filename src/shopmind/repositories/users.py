"""用户表读写。"""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.db.models import UserRecord
from shopmind.schemas import UserInfo


async def upsert_user(session: AsyncSession, user: UserInfo) -> None:
    """按 OIDC sub 幂等写入；已存在则刷新资料、角色与登录时间。"""
    record = await session.get(UserRecord, user.sub)
    now = datetime.now(UTC)
    if record is None:
        session.add(
            UserRecord(
                id=user.sub,
                email=user.email,
                name=user.name,
                role=user.role,
                customer_id=user.customer_id,
                last_login_at=now,
            )
        )
    else:
        record.email = user.email
        record.name = user.name
        record.role = user.role
        record.customer_id = user.customer_id
        record.last_login_at = now
    await session.commit()
