"""LangGraph 会话记忆：有 PostgreSQL 时持久化，否则退回进程内。

- 配置 `DATABASE_URL`：使用 `AsyncPostgresSaver`，进程重启后同一 `thread_id`
  仍能恢复图状态，支持 `/chat/state` 与 `/chat/resume`。
- 未配置或初始化失败：退回 `InMemorySaver`，保证本地与 CI 零外部依赖。
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from shopmind.core.config import settings

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def open_checkpointer() -> AsyncGenerator[BaseCheckpointSaver, None]:
    dsn = settings.checkpoint_dsn
    if not dsn:
        logger.info("checkpointer_memory", reason="DATABASE_URL 未配置")
        yield InMemorySaver()
        return

    try:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    except ImportError:  # pragma: no cover - 依赖缺失时的降级
        logger.warning("checkpointer_memory", reason="Postgres saver 未安装")
        yield InMemorySaver()
        return

    pool: AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
        conninfo=dsn,
        max_size=10,
        open=False,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        },
    )
    try:
        await pool.open(wait=True, timeout=5)
        saver = AsyncPostgresSaver(pool)
        await saver.setup()
    except Exception:  # noqa: BLE001 - 初始化失败时退回内存，不阻断启动
        logger.exception("checkpointer_memory", reason="Postgres 初始化失败")
        await pool.close()
        yield InMemorySaver()
        return

    try:
        logger.info("checkpointer_postgres", max_size=10)
        yield saver
    finally:
        await pool.close()


__all__ = ["open_checkpointer"]
