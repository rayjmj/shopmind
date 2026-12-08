"""用户仓储测试：用 SQLite 验证幂等 upsert。"""

import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from shopmind.db.models import Base, UserRecord
from shopmind.repositories.users import upsert_user
from shopmind.schemas import UserInfo


def test_upsert_user_inserts_then_updates():
    async def run() -> None:
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            await upsert_user(
                session,
                UserInfo(
                    sub="u1",
                    name="张三",
                    email="a@example.com",
                    role="customer",
                    customer_id="u001",
                ),
            )
            await upsert_user(
                session,
                UserInfo(
                    sub="u1",
                    name="张三丰",
                    email="b@example.com",
                    role="analyst",
                    customer_id="a001",
                ),
            )

            record = await session.get(UserRecord, "u1")
            assert record is not None
            assert record.name == "张三丰"
            assert record.email == "b@example.com"
            assert record.role == "analyst"
            assert record.customer_id == "a001"
            assert record.last_login_at is not None

        await engine.dispose()

    asyncio.run(run())
