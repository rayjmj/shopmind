"""聊天路由：只做参数校验与响应组装，业务逻辑在 ChatService。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from agent_portfolio.api.deps import chat_service, current_user, rate_limit
from agent_portfolio.core.config import settings
from agent_portfolio.schemas import ChatRequest, ChatResponse, UserInfo
from agent_portfolio.services.chat import ChatService
from agent_portfolio.services.rate_limit import RateLimitResult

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

    answer = await service.reply(
        message=req.message,
        session_id=req.session_id,
        user_id=user.sub,
    )
    return ChatResponse(answer=answer, session_id=req.session_id)
