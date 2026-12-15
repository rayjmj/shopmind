"""聊天路由：一次性 JSON 与 SSE 流式两个入口，业务逻辑都在 ChatService。"""

import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from shopmind.api.deps import chat_service, current_user, rate_limit
from shopmind.core.config import settings
from shopmind.schemas import (
    AgentResult,
    ChatRequest,
    ChatResponse,
    ChatResumeRequest,
    ChatResumeResponse,
    ChatStateResponse,
    UserInfo,
)
from shopmind.services.chat import ChatService
from shopmind.services.rate_limit import RateLimitResult

router = APIRouter(tags=["chat"])


def _sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def _context(req: ChatRequest) -> dict[str, Any] | None:
    return req.context.model_dump(exclude_none=True) if req.context else None


def _rate_headers(rate: RateLimitResult) -> dict[str, str]:
    return {
        "X-RateLimit-Limit": str(settings.rate_limit_requests),
        "X-RateLimit-Remaining": str(rate.remaining),
    }


def _to_response(result: AgentResult, session_id: str) -> ChatResponse:
    return ChatResponse(
        answer=result.answer,
        session_id=session_id,
        agent=result.agent,
        intent=result.intent,
        citations=result.citations,
        findings=result.findings,
        pending_action=result.pending_action,
        requires_approval=result.requires_approval,
        handoff=result.handoff,
        confidence=result.confidence,
        handoff_suggested=result.handoff_suggested,
        tool_trace=result.tool_trace,
        error_code=result.error_code,
        error_message=result.error_message,
        guardrail_flags=result.guardrail_flags,
        usage=result.usage,
        memory_used=result.memory_used,
    )

@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    response: Response,
    user: Annotated[UserInfo, Depends(current_user)],
    rate: Annotated[RateLimitResult, Depends(rate_limit)],
    service: Annotated[ChatService, Depends(chat_service)],
) -> ChatResponse:
    response.headers.update(_rate_headers(rate))

    result = await service.reply(
        message=req.message,
        session_id=req.session_id,
        user=user,
        context=_context(req),
    )
    return _to_response(result, req.session_id)


@router.get("/chat/state", response_model=ChatStateResponse)
async def chat_state(
    user: Annotated[UserInfo, Depends(current_user)],
    service: Annotated[ChatService, Depends(chat_service)],
    session_id: str = "default",
) -> ChatStateResponse:
    """查看当前 thread 的 checkpoint 快照，便于前端判断是否有可恢复内容。"""
    return await service.get_state(session_id=session_id, user=user)


@router.post("/chat/resume", response_model=ChatResumeResponse)
async def chat_resume(
    req: ChatResumeRequest,
    response: Response,
    user: Annotated[UserInfo, Depends(current_user)],
    rate: Annotated[RateLimitResult, Depends(rate_limit)],
    service: Annotated[ChatService, Depends(chat_service)],
) -> ChatResumeResponse:
    """从 checkpoint 继续执行；已完成会话返回最后一次结果。"""
    response.headers.update(_rate_headers(rate))
    result, resumed = await service.resume(
        session_id=req.session_id, user=user
    )
    return ChatResumeResponse(
        **_to_response(result, req.session_id).model_dump(),
        resumed=resumed,
    )


@router.post("/chat/stream")
async def chat_stream(
    req: ChatRequest,
    user: Annotated[UserInfo, Depends(current_user)],
    rate: Annotated[RateLimitResult, Depends(rate_limit)],
    service: Annotated[ChatService, Depends(chat_service)],
) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        async for event, data in service.stream_reply(
            message=req.message,
            session_id=req.session_id,
            user=user,
            context=_context(req),
        ):
            yield _sse(event, data)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            **_rate_headers(rate),
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
