"""图的组装：只负责连接节点，不处理配置与生命周期。

以后加工具时，在这里插入 tools 节点与条件边：

    agent --(tools_condition)--> tools --> agent
"""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agent_portfolio.agent.nodes.chat import make_chat_node
from agent_portfolio.agent.state import ChatState
from agent_portfolio.core.config import settings
from agent_portfolio.core.exceptions import ConfigurationError


def _default_model() -> ChatOpenAI:
    """按 .env 配置创建真实模型；缺密钥时抛出可映射为 503 的异常。"""
    if not settings.has_api_key:
        raise ConfigurationError("缺少 OPENAI_API_KEY：请在 .env 中配置后再调用模型")
    return ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
    )


def build_chat_graph(
    model: BaseChatModel | None = None,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """编译图。传入 model / checkpointer 便于测试与替换实现。"""
    builder = StateGraph(ChatState)
    # LangGraph 的 add_node 重载无法推导 TypedDict 节点，交由其运行时校验
    builder.add_node("chat", make_chat_node(model or _default_model()))  # type: ignore[call-overload]
    builder.add_edge(START, "chat")
    builder.add_edge("chat", END)
    return builder.compile(checkpointer=checkpointer)
