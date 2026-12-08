"""FastAPI 依赖：把 HTTP 请求转换成 service 需要的对象。

测试里可以用 `app.dependency_overrides[...]` 替换其中任意一个依赖。
"""

from collections.abc import AsyncIterator
from typing import Annotated, cast

from fastapi import Depends, HTTPException, Request
from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.agent.runtime import get_fallback_checkpointer
from shopmind.core.config import settings
from shopmind.core.exceptions import AuthenticationError
from shopmind.schemas import UserInfo
from shopmind.services.approvals import ApprovalService
from shopmind.services.chat import ChatService
from shopmind.services.rate_limit import RateLimiter, RateLimitResult

ANONYMOUS_USER = UserInfo(sub="anonymous", name="Anonymous")


def current_user(request: Request) -> UserInfo:
    """从签名 session cookie 恢复用户；未登录时按配置决定放行或 401。"""
    data = request.session.get("user")
    if isinstance(data, dict):
        return UserInfo.model_validate(data)
    if settings.effective_auth_required:
        raise AuthenticationError("未登录")
    return ANONYMOUS_USER


async def db_session(request: Request) -> AsyncIterator[AsyncSession | None]:
    """未配置 DATABASE_URL 时 yield None，调用方自行跳过持久化。"""
    factory = getattr(request.app.state, "db_session_factory", None)
    if factory is None:
        yield None
        return
    async with factory() as session:
        yield session


def rate_limiter(request: Request) -> RateLimiter:
    return RateLimiter(
        getattr(request.app.state, "redis", None),
        limit=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )


async def rate_limit(
    request: Request,
    user: Annotated[UserInfo, Depends(current_user)],
    limiter: Annotated[RateLimiter, Depends(rate_limiter)],
) -> RateLimitResult:
    """按用户限流；匿名用户退化为按客户端 IP 限流。"""
    if user.sub == ANONYMOUS_USER.sub:
        client = request.client.host if request.client else "unknown"
        key = f"rl:chat:ip:{client}"
    else:
        key = f"rl:chat:user:{user.sub}"

    result = await limiter.check(key)
    if not result.allowed:
        raise HTTPException(
            status_code=429,
            detail="请求过于频繁，请稍后再试",
            headers={"Retry-After": str(result.retry_after)},
        )
    return result


def get_checkpointer(request: Request) -> BaseCheckpointSaver:
    """应用生命周期创建的后端优先；测试/无 lifespan 时退回共享内存实现。"""
    checkpointer = getattr(request.app.state, "checkpointer", None)
    if checkpointer is not None:
        return cast(BaseCheckpointSaver, checkpointer)
    return get_fallback_checkpointer()


async def chat_service(
    session: Annotated[AsyncSession | None, Depends(db_session)],
    checkpointer: Annotated[BaseCheckpointSaver, Depends(get_checkpointer)],
) -> ChatService:
    return ChatService(session, checkpointer=checkpointer)


async def approval_service(
    session: Annotated[AsyncSession | None, Depends(db_session)],
) -> ApprovalService:
    return ApprovalService(session)
