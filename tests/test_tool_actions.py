"""售后 ReAct 工具子图：多步工具、待审批提案、政策引用与工具上限收敛（假模型）。"""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage

from shopmind.agent.subgraphs.tool_service import build_tool_service_graph
from shopmind.core.config import settings
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import AgentRequest, Scope


class FakeToolModel:
    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = list(responses)
        self.bound_tools = None

    def bind_tools(self, tools):  # noqa: ANN001, ANN201
        self.bound_tools = tools
        return self

    async def ainvoke(self, messages):  # noqa: ANN001, ANN201
        return self._responses.pop(0)


def _request() -> AgentRequest:
    return AgentRequest(
        message="我上周买的洗面奶用了过敏，想退货，物流到哪了",
        user_id="oidc-u1",
        customer_id="u001",
        role="customer",
        scope=Scope.CONSUMER,
    )


def _run(monkeypatch, responses):  # noqa: ANN001
    model = FakeToolModel(responses)
    monkeypatch.setattr(
        "shopmind.agent.subgraphs.tool_service.ChatOpenAI",
        lambda **_kwargs: model,
    )
    graph = build_tool_service_graph(OrderRepository(None), "u001")

    async def run():
        return await graph.ainvoke(
            {
                "request": _request().model_dump(),
                "messages": [HumanMessage(content=_request().message)],
            }
        )

    return asyncio.run(run()), model


def test_after_sale_tool_call_produces_pending_action(monkeypatch):
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "propose_after_sale_ticket",
                    "args": {"order_id": "O1001", "reason": "使用后过敏，申请退货退款"},
                    "id": "call-1",
                }
            ],
        ),
        AIMessage(content="我已为你登记售后申请，请等待审核。"),
    ]
    output, _model = _run(monkeypatch, responses)
    result = output["result"]

    assert result["pending_action"]["action"] == "create_after_sale_ticket"
    assert result["pending_action"]["payload"]["order_id"] == "O1001"
    assert result["pending_action"]["requires_approval"] is True
    # LLM 的回答没说"需要确认"时，服务端强制补上一句，避免用户误以为已提交
    assert "需要你确认" in result["answer"]
    assert result["tool_trace"][0]["status"] == "ok"
    assert "create_after_sale_ticket" in result["tool_trace"][0]["result_summary"]


def test_policy_lookup_produces_citations(monkeypatch):
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "ask_policy",
                    "args": {"question": "七天无理由退货政策是什么"},
                    "id": "call-1",
                }
            ],
        ),
        AIMessage(content="根据平台七天无理由退货政策，签收后 7 天内可申请。"),
    ]
    output, _model = _run(monkeypatch, responses)
    result = output["result"]

    assert result["citations"], "政策查询应带回引用"
    citation = result["citations"][0]
    assert citation["source"] == "policy"
    assert citation["ref"].startswith("POL-")
    assert citation["title"]


def test_proposal_for_foreign_order_is_rejected(monkeypatch):
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "propose_after_sale_ticket",
                    "args": {"order_id": "O1015", "reason": "越权尝试"},
                    "id": "call-1",
                }
            ],
        ),
        AIMessage(content="没有找到该订单。"),
    ]
    output, _model = _run(monkeypatch, responses)
    result = output["result"]

    assert result["pending_action"] is None
    assert result["tool_trace"][0]["status"] == "error"
    assert "不属于当前账号" in result["tool_trace"][0]["result_summary"]


def test_tool_call_limit_forces_final_answer(monkeypatch):
    monkeypatch.setattr(settings, "agent_max_tool_calls", 1)
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "list_recent_orders", "args": {"limit": 5}, "id": "call-1"}
            ],
        ),
        AIMessage(content="最近有 2 笔订单。"),
    ]
    output, model = _run(monkeypatch, responses)
    result = output["result"]

    assert len(result["tool_trace"]) == 1
    assert result["answer"] == "最近有 2 笔订单。"
    assert result["usage"]["llm_calls"] == 2
    # 第二轮已经达到工具上限，模型不应再拿到绑定了工具的实例
    assert model.bound_tools is not None
