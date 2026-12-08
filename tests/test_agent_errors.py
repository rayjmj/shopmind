"""节点错误回复、超时、重试与图级兜底测试。"""

import asyncio

import pytest
from fastapi.testclient import TestClient

from shopmind.api.deps import current_user
from shopmind.core.config import settings
from shopmind.main import app
from shopmind.schemas import AgentName, AgentResult, Intent, UserInfo
from shopmind.services.catalog import CatalogService

CUSTOMER = UserInfo(
    sub="oidc-u1", name="张三", role="customer", customer_id="u001"
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(user: UserInfo) -> None:
    app.dependency_overrides[current_user] = lambda: user


def test_sub_agent_failure_returns_friendly_error(client, monkeypatch):
    async def boom(self, request):  # noqa: ANN001, ANN201
        raise RuntimeError("catalog down")

    monkeypatch.setattr(CatalogService, "recommend", boom)
    monkeypatch.setattr(settings, "agent_max_retries", 0)
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "推荐油皮洗面奶"})

    data = resp.json()
    assert resp.status_code == 200
    assert data["error_code"] == "shopping_failed"
    assert "商品检索暂时不可用" in data["answer"]
    assert data["confidence"] == 0.1


def test_sub_agent_retries_then_succeeds(client, monkeypatch):
    calls = {"count": 0}

    async def flaky(self, request):  # noqa: ANN001, ANN201
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("transient")
        return AgentResult(
            agent=AgentName.SHOPPING,
            intent=Intent.PRE_SALES,
            answer="ok",
            confidence=0.9,
        )

    monkeypatch.setattr(CatalogService, "recommend", flaky)
    monkeypatch.setattr(settings, "agent_max_retries", 1)
    monkeypatch.setattr(settings, "agent_retry_backoff_seconds", 0)
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "推荐油皮洗面奶"})

    data = resp.json()
    assert calls["count"] == 2
    assert data["answer"] == "ok"
    assert data["error_code"] is None


def test_sub_agent_timeout_returns_timeout_code(client, monkeypatch):
    async def slow(self, request):  # noqa: ANN001, ANN201
        await asyncio.sleep(0.5)
        return AgentResult(
            agent=AgentName.SHOPPING,
            intent=Intent.PRE_SALES,
            answer="too late",
        )

    monkeypatch.setattr(CatalogService, "recommend", slow)
    monkeypatch.setattr(settings, "agent_node_timeout_seconds", 0.01)
    monkeypatch.setattr(settings, "agent_max_retries", 0)
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "推荐油皮洗面奶"})

    data = resp.json()
    assert resp.status_code == 200
    assert data["error_code"] == "shopping_timeout"
    assert "暂时不可用" in data["answer"]


def test_graph_failure_returns_friendly_result(client, monkeypatch):
    class BrokenGraph:
        async def ainvoke(self, state, config=None):  # noqa: ANN001, ANN201
            raise RuntimeError("graph down")

    monkeypatch.setattr(
        "shopmind.services.chat.build_supervisor",
        lambda *args, **kwargs: BrokenGraph(),
    )
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "我的订单到哪了"})

    data = resp.json()
    assert resp.status_code == 200
    assert data["error_code"] == "supervisor_failed"
    assert "系统暂时不可用" in data["answer"]
    assert data["intent"] == "after_sales"


def test_mixed_partial_failure_keeps_error_code(client, monkeypatch):
    async def boom(self, request):  # noqa: ANN001, ANN201
        raise RuntimeError("catalog down")

    monkeypatch.setattr(CatalogService, "recommend", boom)
    monkeypatch.setattr(settings, "agent_max_retries", 0)
    _login(CUSTOMER)

    resp = client.post(
        "/chat", json={"message": "我的订单到哪了，顺便推荐洗面奶"}
    )

    data = resp.json()
    assert data["intent"] == "mixed"
    assert data["error_code"] == "shopping_failed"
    assert "商品检索暂时不可用" in data["answer"]
    assert "售后处理" in data["answer"]
