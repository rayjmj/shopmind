"""分层回归测试：图、service、/chat 接口，全程不调用真实模型。"""

import asyncio

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langgraph.graph.state import CompiledStateGraph
from pydantic import SecretStr

from agent_portfolio.agent.graphs.chat import build_chat_graph
from agent_portfolio.agent.runtime import reset_chat_graph
from agent_portfolio.api.deps import chat_service
from agent_portfolio.core.checkpointer import create_checkpointer
from agent_portfolio.core.config import settings
from agent_portfolio.main import app
from agent_portfolio.services.chat import ChatService


def _graph_with(replies: list[str]) -> CompiledStateGraph:
    return build_chat_graph(
        model=FakeListChatModel(responses=replies),
        checkpointer=create_checkpointer(),
    )


def test_graph_returns_model_answer():
    graph = _graph_with(["你好，我是演示助手"])

    result = graph.invoke(
        {"messages": [("user", "在吗")]},
        config={"configurable": {"thread_id": "t1"}},
    )

    assert result["messages"][-1].content == "你好，我是演示助手"


def test_same_thread_keeps_history():
    graph = _graph_with(["第一轮", "第二轮"])
    config = {"configurable": {"thread_id": "s1"}}

    graph.invoke({"messages": [("user", "第一问")]}, config=config)
    graph.invoke({"messages": [("user", "第二问")]}, config=config)

    messages = graph.get_state(config).values["messages"]
    # System Message 不落库，只有每轮的用户与模型消息
    assert [m.type for m in messages] == ["human", "ai", "human", "ai"]


def test_service_returns_model_text():
    service = ChatService(_graph_with(["服务层回答"]))

    answer = asyncio.run(service.reply(message="你好", session_id="svc", user_id="u1"))

    assert answer == "服务层回答"


@pytest.fixture
def graph() -> CompiledStateGraph:
    return _graph_with(["好的", "又见面了"])


@pytest.fixture
def client(graph):
    app.dependency_overrides[chat_service] = lambda: ChatService(graph)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_chat_endpoint(client):
    resp = client.post("/chat", json={"message": "你好"})

    assert resp.status_code == 200
    assert resp.json() == {"answer": "好的", "session_id": "default"}


def test_chat_endpoint_reuses_session_history(client, graph):
    client.post("/chat", json={"message": "你好", "session_id": "web"})
    resp = client.post("/chat", json={"message": "还认识我吗", "session_id": "web"})

    assert resp.json()["answer"] == "又见面了"
    state = graph.get_state({"configurable": {"thread_id": "web"}})
    assert len(state.values["messages"]) == 4


def test_chat_rejects_empty_message(client):
    assert client.post("/chat", json={"message": ""}).status_code == 422


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_missing_api_key_maps_to_503(monkeypatch):
    reset_chat_graph()
    monkeypatch.setattr(settings, "openai_api_key", SecretStr(""))

    with TestClient(app) as test_client:
        resp = test_client.post("/chat", json={"message": "你好"})

    assert resp.status_code == 503
    assert "OPENAI_API_KEY" in resp.json()["detail"]


def test_request_id_is_generated_and_echoed(client):
    generated = client.get("/health")

    assert generated.headers.get("X-Request-ID")

    echoed = client.get("/health", headers={"X-Request-ID": "req-123"})
    assert echoed.headers["X-Request-ID"] == "req-123"


def test_request_log_carries_request_id(client, caplog):
    with caplog.at_level("INFO"):
        client.get("/health", headers={"X-Request-ID": "req-log"})

    assert "req-log" in caplog.text


def test_metrics_endpoint(client):
    client.post("/chat", json={"message": "你好"})

    resp = client.get("/metrics")

    assert resp.status_code == 200
    assert "http_requests_total" in resp.text


def test_chat_sets_rate_limit_headers(client):
    resp = client.post("/chat", json={"message": "你好"})

    assert resp.headers["X-RateLimit-Limit"] == "30"
    assert resp.headers["X-RateLimit-Remaining"] == "30"


def test_chat_returns_429_when_rate_limited(client):
    from fastapi import HTTPException

    from agent_portfolio.api.deps import rate_limit

    def deny() -> None:
        raise HTTPException(
            status_code=429,
            detail="too many",
            headers={"Retry-After": "60"},
        )

    app.dependency_overrides[rate_limit] = deny
    resp = client.post("/chat", json={"message": "你好"})

    assert resp.status_code == 429
    assert resp.headers["Retry-After"] == "60"


def test_readiness_reports_disabled_services(client):
    resp = client.get("/health/ready")

    assert resp.status_code == 200
    assert resp.json()["checks"] == {
        "postgres": "disabled",
        "redis": "disabled",
        "milvus": "disabled",
    }
