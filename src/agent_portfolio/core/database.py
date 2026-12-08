"""异步 PostgreSQL 引擎与会话工厂；未配置 DATABASE_URL 时返回 None。"""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from agent_portfolio.core.config import settings


def create_engine() -> AsyncEngine | None:
    dsn = settings.database_dsn
    if not dsn:
        return None
    return create_async_engine(dsn, pool_pre_ping=True)


def create_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
