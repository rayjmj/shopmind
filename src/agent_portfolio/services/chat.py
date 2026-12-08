"""聊天用例：一轮对话 = 调用图 + 维护 thread_id + 提取文本。

这一层不依赖 FastAPI，HTTP 之外（CLI、批处理）也能直接复用。
"""

from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from agent_portfolio.core.langfuse import get_langfuse_handler


class ChatService:
    def __init__(self, graph: CompiledStateGraph) -> None:
        self._graph = graph

    async def reply(self, *, message: str, session_id: str, user_id: str) -> str:
        config: RunnableConfig = {
            "configurable": {"thread_id": session_id},
            "metadata": {
                "langfuse_user_id": user_id,
                "langfuse_session_id": session_id,
            },
        }
        handler = get_langfuse_handler()
        if handler is not None:
            config["callbacks"] = [handler]

        result = await self._graph.ainvoke(
            {"messages": [HumanMessage(content=message)]},
            config=config,
        )
        return _text_of(result["messages"][-1])


def _text_of(message: BaseMessage) -> str:
    """兼容纯文本与 content blocks（部分 OpenAI 兼容接口会返回列表）。"""
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        block if isinstance(block, str) else str(block.get("text", ""))
        for block in content
    )
