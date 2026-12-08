"""健康检查：liveness 不依赖外部服务，readiness 检查已配置的依赖。"""

import asyncio
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from agent_portfolio.core.config import settings

router = APIRouter(tags=["meta"])


@router.get("/health")
def health() -> dict[str, str]:
    """存活探针，同时回显当前模型名，方便确认配置生效。"""
    return {"status": "ok", "model": settings.chat_model}


@router.get("/health/ready")
async def readiness(request: Request) -> JSONResponse:
    """就绪探针：未配置的依赖标为 disabled，已配置但不可用返回 503。"""
    checks: dict[str, str] = {}

    factory = getattr(request.app.state, "db_session_factory", None)
    if factory is None:
        checks["postgres"] = "disabled"
    else:
        try:
            async with factory() as session:
                await session.execute(text("SELECT 1"))
            checks["postgres"] = "up"
        except Exception:  # noqa: BLE001 - 探针只关心可用性
            checks["postgres"] = "down"

    redis = getattr(request.app.state, "redis", None)
    if redis is None:
        checks["redis"] = "disabled"
    else:
        try:
            await redis.ping()
            checks["redis"] = "up"
        except Exception:  # noqa: BLE001
            checks["redis"] = "down"

    milvus = getattr(request.app.state, "milvus", None)
    if milvus is None:
        checks["milvus"] = "disabled"
    else:
        try:
            await asyncio.to_thread(milvus.list_collections)
            checks["milvus"] = "up"
        except Exception:  # noqa: BLE001
            checks["milvus"] = "down"

    payload: dict[str, Any] = {
        "status": "ok" if all(v != "down" for v in checks.values()) else "degraded",
        "checks": checks,
    }
    return JSONResponse(
        status_code=200 if payload["status"] == "ok" else 503,
        content=payload,
    )
