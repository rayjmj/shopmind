"""Langfuse 接线测试：默认关闭，开启时把元数据与 callback 传给图。"""

import asyncio

from langchain_core.messages import AIMessage

from agent_portfolio.core.config import settings
from agent_portfolio.core.langfuse import get_langfuse_handler
from agent_portfolio.services.chat import ChatService


class RecordingGraph:
    def __init__(self) -> None:
        self.config = None

    async def ainvoke(self, inputs, config=None):
        self.config = config
        return {"messages": [AIMessage(content="ok")]}


def test_langfuse_disabled_by_default():
    assert settings.langfuse_enabled is False
    assert get_langfuse_handler() is None


def test_chat_service_passes_langfuse_metadata():
    graph = RecordingGraph()
    service = ChatService(graph)  # type: ignore[arg-type]

    answer = asyncio.run(
        service.reply(message="你好", session_id="s1", user_id="u1")
    )

    assert answer == "ok"
    assert graph.config["configurable"]["thread_id"] == "s1"
    assert graph.config["metadata"]["langfuse_user_id"] == "u1"
    assert graph.config["metadata"]["langfuse_session_id"] == "s1"


def test_chat_service_attaches_handler_when_enabled(monkeypatch):
    fake_handler = object()
    monkeypatch.setattr(
        "agent_portfolio.services.chat.get_langfuse_handler",
        lambda: fake_handler,
    )
    graph = RecordingGraph()
    service = ChatService(graph)  # type: ignore[arg-type]

    asyncio.run(service.reply(message="你好", session_id="s1", user_id="u1"))

    assert graph.config["callbacks"] == [fake_handler]
