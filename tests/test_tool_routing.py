"""Supervisor 工具路由：售后请求在配置模型密钥后默认走 LLM 工具子图，失败或无密钥回退确定性链路。"""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from shopmind.api.deps import current_user
from shopmind.core.config import settings
from shopmind.main import app
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    Intent,
    PendingAction,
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


class FakeToolGraph:
    def __init__(self, answer: str = "工具调用结果", pending: bool = False) -> None:
        self._answer = answer
        self._pending = pending

    async def ainvoke(self, payload):  # noqa: ANN001, ANN201
        return {
            "result": AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer=self._answer,
                pending_action=(
                    PendingAction(
                        action="create_after_sale_ticket",
                        payload={"order_id": "O1001", "reason": "过敏"},
                    )
                    if self._pending
                    else None
                ),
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


def _enable_tools(monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setattr(settings, "agent_tool_calling_enabled", True)
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("sk-test"))


def test_simple_after_sales_also_uses_tool_graph_when_enabled(client, monkeypatch):
    """即使是「我要申请退货」这种简单请求，配置了模型密钥也交给 LLM 自主决定调用哪些工具。"""
    _enable_tools(monkeypatch)
    monkeypatch.setattr(
        "shopmind.agent.supervisor.build_tool_service_graph",
        lambda *_args, **_kwargs: FakeToolGraph(
            answer="工具调用结果：已生成待审批工单，需要你确认。", pending=True
        ),
    )
    _login()

    resp = client.post("/chat", json={"message": "我要申请退货"})

    data = resp.json()
    assert data["answer"].startswith("工具调用结果")
    assert data["tool_trace"][0]["tool"] == "get_shipment"
    assert data["pending_action"]["action"] == "create_after_sale_ticket"


def test_missing_pending_action_is_backfilled_by_policy(client, monkeypatch):
    """LLM 工具链查了订单却没生成审批动作时，由确定性规则补上待审批工单。"""
    _enable_tools(monkeypatch)
    monkeypatch.setattr(
        "shopmind.agent.supervisor.build_tool_service_graph",
        lambda *_args, **_kwargs: FakeToolGraph(),
    )
    _login()

    resp = client.post("/chat", json={"message": "我要申请退货"})

    data = resp.json()
    assert data["pending_action"]["action"] == "create_after_sale_ticket"
    assert "确认" in data["answer"]
    # 保留下来的 LLM 工具 trace 仍然可见
    assert data["tool_trace"][0]["tool"] == "get_shipment"


def test_supervisor_uses_tool_graph_when_enabled(client, monkeypatch):
    _enable_tools(monkeypatch)
    monkeypatch.setattr(
        "shopmind.agent.supervisor.build_tool_service_graph",
        lambda *_args, **_kwargs: FakeToolGraph(),
    )
    _login()

    resp = client.post("/chat", json={"message": "我的订单到哪了"})

    data = resp.json()
    assert data["answer"] == "工具调用结果"
    assert data["tool_trace"][0]["tool"] == "get_shipment"


def test_without_api_key_falls_back_to_deterministic(client, monkeypatch):
    """没有模型密钥时不调用 LLM 工具链（build_tool_service_graph 不应被构造）。"""
    _enable_tools(monkeypatch)
    monkeypatch.setattr(settings, "openai_api_key", None)

    def _boom(*_args, **_kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("无模型密钥时不应构造 LLM 工具子图")

    monkeypatch.setattr(
        "shopmind.agent.supervisor.build_tool_service_graph", _boom
    )
    _login()

    resp = client.post("/chat", json={"message": "我的订单到哪了"})

    data = resp.json()
    assert "顺丰" in data["answer"]
    assert data["error_code"] is None


def test_tool_graph_failure_falls_back_to_deterministic(client, monkeypatch):
    class BrokenToolGraph:
        async def ainvoke(self, payload):  # noqa: ANN001, ANN201
            raise RuntimeError("tool graph down")

    _enable_tools(monkeypatch)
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
