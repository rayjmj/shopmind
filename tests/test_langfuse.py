"""Langfuse 接线测试：默认关闭，开启时把元数据与 callback 传给图。"""

import asyncio

from shopmind.core.config import settings
from shopmind.core.langfuse import get_langfuse_handler
from shopmind.schemas import AgentName, AgentResult, Intent, UserInfo
from shopmind.services.chat import ChatService

USER = UserInfo(sub="u1", name="测试用户", role="customer", customer_id="u001")


class RecordingGraph:
    def __init__(self) -> None:
        self.config = None

    async def ainvoke(self, inputs, config=None):
        self.config = config
        return {
            "final": AgentResult(
                agent=AgentName.SUPERVISOR,
                intent=Intent.UNKNOWN,
                answer="ok",
            ).model_dump()
        }


def test_langfuse_disabled_by_default():
    assert settings.langfuse_enabled is False
    assert get_langfuse_handler() is None


def test_chat_service_passes_langfuse_metadata(monkeypatch):
    graph = RecordingGraph()
    monkeypatch.setattr(
        "shopmind.services.chat.build_supervisor",
        lambda *_args, **_kwargs: graph,
    )
    service = ChatService(None)

    result = asyncio.run(
        service.reply(message="你好", session_id="s1", user=USER)
    )

    assert result.answer == "ok"
    assert graph.config["configurable"]["thread_id"] == "u1:s1"
    assert graph.config["metadata"]["langfuse_user_id"] == "u1"
    assert graph.config["metadata"]["langfuse_session_id"] == "s1"


def test_chat_service_attaches_handler_when_enabled(monkeypatch):
    fake_handler = object()
    graph = RecordingGraph()
    monkeypatch.setattr(
        "shopmind.services.chat.get_langfuse_handler",
        lambda: fake_handler,
    )
    monkeypatch.setattr(
        "shopmind.services.chat.build_supervisor",
        lambda *_args, **_kwargs: graph,
    )
    service = ChatService(None)

    asyncio.run(service.reply(message="你好", session_id="s1", user=USER))

    assert graph.config["callbacks"] == [fake_handler]
