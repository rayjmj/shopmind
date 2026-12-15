"""聊天用例：把用户请求交给 Supervisor，并挂上 Langfuse metadata。"""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import structlog
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.agent.runtime import get_fallback_checkpointer
from shopmind.agent.supervisor import build_supervisor, classify
from shopmind.core.config import settings
from shopmind.core.exceptions import AppError, NotFoundError
from shopmind.core.langfuse import get_langfuse_handler
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    ChatMessageView,
    ChatStateResponse,
    Intent,
    Scope,
    UserInfo,
)
from shopmind.services.approvals import ApprovalService
from shopmind.services.memory import (
    extract_preference,
    get_memory_store,
    is_forget_command,
)

logger = structlog.get_logger(__name__)


def _chunks(text: str, size: int = 12) -> list[str]:
    return [text[index : index + size] for index in range(0, len(text), size)]


def _first_intent(request: AgentRequest) -> Intent:
    try:
        intents = classify(request)
    except Exception:  # noqa: BLE001 - 路由兜底失败时按未知意图处理
        return Intent.UNKNOWN
    return intents[0] if intents else Intent.UNKNOWN


def _message_view(message: Any) -> ChatMessageView:
    if isinstance(message, dict):
        role = str(message.get("role") or message.get("type") or "unknown")
        content = message.get("content", "")
    else:
        role = str(getattr(message, "type", "unknown"))
        content = getattr(message, "content", "")
    if not isinstance(content, str):
        content = str(content)
    return ChatMessageView(role=role, content=content)


class ChatService:
    def __init__(
        self,
        session: AsyncSession | None,
        *,
        checkpointer: BaseCheckpointSaver | None = None,
    ) -> None:
        self._session = session
        self._checkpointer = checkpointer or get_fallback_checkpointer()

    async def reply(
        self,
        *,
        message: str,
        session_id: str,
        user: UserInfo,
        context: dict[str, Any] | None = None,
    ) -> AgentResult:
        return await self._invoke(
            message=message,
            session_id=session_id,
            user=user,
            context=context,
        )

    async def stream_reply(
        self,
        *,
        message: str,
        session_id: str,
        user: UserInfo,
        context: dict[str, Any] | None = None,
    ) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """按 SSE 事件产出：start → meta → delta... → result → done。"""
        yield "start", {"session_id": session_id}
        try:
            result = await self._invoke(
                message=message,
                session_id=session_id,
                user=user,
                context=context,
            )
        except Exception:  # noqa: BLE001 - 流已开始，只能以事件形式报错
            logger.exception("chat_stream_failed")
            yield "error", {"detail": "服务暂时不可用，请稍后再试"}
            return

        yield "meta", {
            "session_id": session_id,
            "agent": result.agent.value,
            "intent": result.intent.value,
        }
        for chunk in _chunks(result.answer):
            yield "delta", {"text": chunk}
            # 让出事件循环，前端才能逐段渲染而不是一次性收到
            await asyncio.sleep(0.02)

        payload = result.model_dump(mode="json")
        # 与 /chat 的 ChatResponse 对齐：属性 + 会话号一并返回
        payload["requires_approval"] = result.requires_approval
        payload["session_id"] = session_id
        yield "result", payload
        yield "done", {}

    async def get_state(
        self,
        *,
        session_id: str,
        user: UserInfo,
    ) -> ChatStateResponse:
        """读取当前 thread 的 checkpoint 快照。"""
        graph = build_supervisor(
            self._session, checkpointer=self._checkpointer
        )
        snapshot = await graph.aget_state(self._config(session_id, user))
        values = dict(snapshot.values or {})
        if not values:
            return ChatStateResponse(session_id=session_id, has_state=False)

        return ChatStateResponse(
            session_id=session_id,
            has_state=True,
            next=list(snapshot.next),
            request=values.get("request"),
            messages=[
                _message_view(item) for item in values.get("messages", [])
            ],
            final=values.get("final"),
        )

    async def resume(
        self,
        *,
        session_id: str,
        user: UserInfo,
    ) -> tuple[AgentResult, bool]:
        """从 checkpoint 继续执行；已完成的会话直接返回最后一次结果。"""
        graph = build_supervisor(
            self._session, checkpointer=self._checkpointer
        )
        config = self._config(session_id, user)
        snapshot = await graph.aget_state(config)
        values = dict(snapshot.values or {})
        if not values:
            raise NotFoundError("没有可恢复的会话")

        if not snapshot.next:
            final = values.get("final")
            if not final:
                raise AppError("会话没有可恢复的结果")
            return AgentResult.model_validate(final), False

        intent = Intent.UNKNOWN
        try:
            intent = _first_intent(
                AgentRequest.model_validate(values.get("request"))
            )
        except Exception:  # noqa: BLE001 - 历史 request 损坏时仍尝试恢复
            logger.warning("resume_request_invalid")

        try:
            output = await graph.ainvoke(None, config=config)
            result = AgentResult.model_validate(output["final"])
        except Exception as exc:  # noqa: BLE001 - 恢复失败也返回友好回复
            logger.exception("chat_resume_failed")
            result = AgentResult(
                agent=AgentName.SUPERVISOR,
                intent=intent,
                answer="恢复会话失败，请稍后再试。",
                confidence=0.1,
                error_code="resume_failed",
                error_message=str(exc)[:300] or exc.__class__.__name__,
            )

        return await self._persist_pending(result, user, session_id), True

    def _config(self, session_id: str, user: UserInfo) -> RunnableConfig:
        config: RunnableConfig = {
            # 不能直接信前端 session_id：同一浏览器的不同用户必须隔离
            "configurable": {"thread_id": f"{user.sub}:{session_id}"},
            "recursion_limit": settings.agent_recursion_limit,
            "metadata": {
                "langfuse_user_id": user.sub,
                "langfuse_session_id": session_id,
                "langfuse_tags": ["shopmind", user.role],
            },
        }
        handler = get_langfuse_handler()
        if handler is not None:
            config["callbacks"] = [handler]
        return config

    async def _persist_pending(
        self,
        result: AgentResult,
        user: UserInfo,
        session_id: str,
    ) -> AgentResult:
        """高风险动作先落审批单，前端必须拿到 id 才能确认执行。"""
        if result.pending_action is None:
            return result
        try:
            pending = await ApprovalService(self._session).create_pending(
                user=user,
                session_id=session_id,
                pending=result.pending_action,
            )
        except Exception as exc:  # noqa: BLE001 - 审批落库失败不阻断回答
            logger.exception("approval_persist_failed")
            return result.model_copy(
                update={
                    "error_code": (
                        result.error_code or "approval_persist_failed"
                    ),
                    "error_message": (
                        result.error_message or str(exc)[:300]
                    ),
                }
            )
        return result.model_copy(update={"pending_action": pending})

    async def _invoke(
        self,
        *,
        message: str,
        session_id: str,
        user: UserInfo,
        context: dict[str, Any] | None,
    ) -> AgentResult:
        merged_context: dict[str, Any] = dict(context or {})
        memory_items: list[dict[str, str]] = []
        if settings.memory_enabled:
            store = get_memory_store()
            try:
                if is_forget_command(message):
                    await store.clear(user.sub)
                else:
                    extracted = extract_preference(message)
                    if extracted:
                        await store.remember(user.sub, extracted[0], extracted[1])
                memory_items = await store.list(user.sub)
            except Exception:  # noqa: BLE001 - 记忆故障不影响主链路
                logger.exception("long_term_memory_failed")
                memory_items = []
            if memory_items:
                merged_context["long_term_memory"] = memory_items

        request = AgentRequest(
            message=message,
            user_id=user.sub,
            customer_id=user.customer_id,
            role=user.role,
            scope=Scope.ANALYST if user.role == "analyst" else Scope.CONSUMER,
            session_id=session_id,
            context=merged_context,
        )
        config = self._config(session_id, user)
        state: dict[str, Any] = {
            "request": request.model_dump(),
            "messages": [HumanMessage(content=message)],
        }

        try:
            graph = build_supervisor(
                self._session, checkpointer=self._checkpointer
            )
            output = await graph.ainvoke(state, config=config)
            result = AgentResult.model_validate(output["final"])
        except Exception as exc:  # noqa: BLE001 - 图级失败也返回友好回复
            logger.exception("supervisor_failed")
            result = AgentResult(
                agent=AgentName.SUPERVISOR,
                intent=_first_intent(request),
                answer="系统暂时不可用，请稍后再试。",
                confidence=0.1,
                error_code="supervisor_failed",
                error_message=str(exc)[:300] or exc.__class__.__name__,
            )

        if memory_items and not result.memory_used:
            result = result.model_copy(
                update={
                    "memory_used": [
                        f"{item.get('key', '偏好')}: {item.get('value', '')}"
                        for item in memory_items
                    ]
                }
            )
        return await self._persist_pending(result, user, session_id)
