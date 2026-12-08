"""对话节点：把历史消息交给模型，返回一条新的 AI 消息。"""

from collections.abc import Callable
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

from agent_portfolio.agent.prompts import build_system_message
from agent_portfolio.agent.state import ChatState


def make_chat_node(
    model: BaseChatModel,
) -> Callable[[ChatState], dict[str, Any]]:
    """工厂函数：注入模型，测试时可替换成假模型。"""

    def chat(state: ChatState) -> dict[str, Any]:
        messages = [build_system_message(), *state["messages"]]
        return {"messages": [model.invoke(messages)]}

    return chat
