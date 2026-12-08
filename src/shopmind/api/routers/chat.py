"""聊天路由：只做参数校验与响应组装，业务逻辑在 ChatService。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from shopmind.api.deps import chat_service, current_user, rate_limit
from shopmind.core.config import settings
from shopmind.schemas import ChatRequest, ChatResponse, UserInfo
from shopmind.services.chat import ChatService
from shopmind.services.rate_limit import RateLimitResult

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    response: Response,
    user: Annotated[UserInfo, Depends(current_user)],
    rate: Annotated[RateLimitResult, Depends(rate_limit)],
    service: Annotated[ChatService, Depends(chat_service)],
) -> ChatResponse:
    response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_requests)
    response.headers["X-RateLimit-Remaining"] = str(rate.remaining)

    result = await service.reply(
        message=req.message,
        session_id=req.session_id,
        user=user,
    )
    return ChatResponse(
        answer=result.answer,
        session_id=req.session_id,
        agent=result.agent,
        intent=result.intent,
        citations=result.citations,
        findings=result.findings,
        pending_action=result.pending_action,
        requires_approval=result.requires_approval,
        handoff=result.handoff,
    )
