"""聊天用例：把用户请求交给 Supervisor，并挂上 Langfuse metadata。"""

from typing import Any

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.agent.runtime import get_shared_checkpointer
from shopmind.agent.supervisor import build_supervisor
from shopmind.core.langfuse import get_langfuse_handler
from shopmind.schemas import AgentRequest, AgentResult, Scope, UserInfo


class ChatService:
    def __init__(self, session: AsyncSession | None) -> None:
        self._session = session

    async def reply(
        self, *, message: str, session_id: str, user: UserInfo
    ) -> AgentResult:
        graph = build_supervisor(
            self._session, checkpointer=get_shared_checkpointer()
        )
        request = AgentRequest(
            message=message,
            user_id=user.sub,
            customer_id=user.customer_id,
            role=user.role,
            scope=Scope.ANALYST if user.role == "analyst" else Scope.CONSUMER,
            session_id=session_id,
        )
        config: RunnableConfig = {
            "configurable": {"thread_id": session_id},
            "metadata": {
                "langfuse_user_id": user.sub,
                "langfuse_session_id": session_id,
                "langfuse_tags": ["shopmind", user.role],
            },
        }
        handler = get_langfuse_handler()
        if handler is not None:
            config["callbacks"] = [handler]

        state: dict[str, Any] = {
            "request": request.model_dump(),
            "messages": [HumanMessage(content=message)],
        }
        output = await graph.ainvoke(state, config=config)
        return AgentResult.model_validate(output["final"])
