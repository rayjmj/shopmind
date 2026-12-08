"""工具调用路由判定：简单请求保持确定性，多步请求才走 LLM 工具。"""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from shopmind.agent.supervisor import _should_use_tools
from shopmind.api.deps import current_user
from shopmind.core.config import settings
from shopmind.main import app
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    Intent,
    Scope,
    ToolCallTrace,
    UserInfo,
)

CUSTOMER = UserInfo(
    sub="oidc-u1", name="张三", role="customer", customer_id="u001"
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login() -> None:
    app.dependency_overrides[current_user] = lambda: CUSTOMER


def _request(message: str, customer_id: str | None = "u001") -> AgentRequest:
    return AgentRequest(
        message=message,
        user_id="oidc-u1",
        customer_id=customer_id,
        role="customer",
        scope=Scope.CONSUMER,
    )


def test_multi_step_message_uses_tools():
    request = _request("我上周买的洗面奶用了过敏，物流到哪了")
    assert _should_use_tools(request) is True


def test_order_logistics_uses_tools():
    assert _should_use_tools(_request("我的订单到哪了")) is True


def test_simple_refund_stays_deterministic():
    assert _should_use_tools(_request("我要申请退货")) is False


def test_anonymous_user_never_uses_tools():
    assert _should_use_tools(_request("我的订单到哪了", customer_id=None)) is False


def test_supervisor_uses_tool_graph_when_enabled(client, monkeypatch):
    class FakeToolGraph:
        async def ainvoke(self, payload):  # noqa: ANN001, ANN201
            return {
                "result": AgentResult(
                    agent=AgentName.SERVICE,
                    intent=Intent.AFTER_SALES,
                    answer="工具调用结果",
                    tool_trace=[
                        ToolCallTrace(
                            tool="get_shipment",
                            args={"order_id": "O1001"},
                            status="ok",
                            latency_ms=12.0,
                            result_summary="顺丰速运 · 已签收",
                        )
                    ],
                ).model_dump()
            }

    monkeypatch.setattr(
        settings, "agent_tool_calling_enabled", True
    )
    monkeypatch.setattr(
        settings, "openai_api_key", SecretStr("sk-test")
    )
    monkeypatch.setattr(
        "shopmind.agent.supervisor.build_tool_service_graph",
        lambda *_args, **_kwargs: FakeToolGraph(),
    )
    _login()

    resp = client.post("/chat", json={"message": "我的订单到哪了"})

    data = resp.json()
    assert data["answer"] == "工具调用结果"
    assert data["tool_trace"][0]["tool"] == "get_shipment"


def test_tool_graph_failure_falls_back_to_deterministic(client, monkeypatch):
    class BrokenToolGraph:
        async def ainvoke(self, payload):  # noqa: ANN001, ANN201
            raise RuntimeError("tool graph down")

    monkeypatch.setattr(
        settings, "agent_tool_calling_enabled", True
    )
    monkeypatch.setattr(
        settings, "openai_api_key", SecretStr("sk-test")
    )
    monkeypatch.setattr(settings, "agent_max_retries", 0)
    monkeypatch.setattr(
        "shopmind.agent.supervisor.build_tool_service_graph",
        lambda *_args, **_kwargs: BrokenToolGraph(),
    )
    _login()

    resp = client.post("/chat", json={"message": "我的订单到哪了"})

    data = resp.json()
    assert "顺丰" in data["answer"]
    assert data["error_code"] is None
