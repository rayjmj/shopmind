"""应用生命周期：按需创建 DB / Redis / Langfuse，并在退出时释放。"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from shopmind.core.checkpointer import open_checkpointer
from shopmind.core.database import create_engine, create_session_factory
from shopmind.core.langfuse import init_langfuse, shutdown_langfuse
from shopmind.core.milvus import close_milvus_client, create_milvus_client
from shopmind.core.redis import create_redis
from shopmind.services.memory import init_memory_store


@asynccontextmanager
async def app_lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    engine = create_engine()
    app.state.db_engine = engine
    app.state.db_session_factory = (
        create_session_factory(engine) if engine is not None else None
    )
    redis = create_redis()
    app.state.redis = redis
    # 长期记忆：有 Redis 走 Redis Hash，否则进程内兜底
    init_memory_store(redis)
    milvus = create_milvus_client()
    app.state.milvus = milvus

    init_langfuse()
    async with open_checkpointer() as checkpointer:
        app.state.checkpointer = checkpointer
        try:
            yield
        finally:
            init_memory_store(None)
            if redis is not None:
                await redis.aclose()
            if engine is not None:
                await engine.dispose()
            close_milvus_client(milvus)
            shutdown_langfuse()
