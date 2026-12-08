"""工具调用子图的执行与 trace 测试（用假模型替代真实 LLM）。"""

import asyncio

from langchain_core.messages import AIMessage, HumanMessage

from shopmind.agent.subgraphs.tool_service import build_tool_service_graph
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import AgentRequest, Scope


class FakeToolModel:
    def __init__(self, responses: list[AIMessage]) -> None:
        self._responses = list(responses)

    def bind_tools(self, tools):  # noqa: ANN001, ANN201
        return self

    async def ainvoke(self, messages):  # noqa: ANN001, ANN201
        return self._responses.pop(0)


def _request() -> AgentRequest:
    return AgentRequest(
        message="我的订单到哪了",
        user_id="oidc-u1",
        customer_id="u001",
        role="customer",
        scope=Scope.CONSUMER,
    )


def test_tool_graph_records_trace(monkeypatch):
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "list_recent_orders",
                    "args": {"limit": 5},
                    "id": "call-1",
                }
            ],
        ),
        AIMessage(content="最近有 2 笔订单，订单 O1001 已签收。"),
    ]
    monkeypatch.setattr(
        "shopmind.agent.subgraphs.tool_service.ChatOpenAI",
        lambda **_kwargs: FakeToolModel(responses),
    )

    graph = build_tool_service_graph(OrderRepository(None), "u001")

    async def run():
        return await graph.ainvoke(
            {
                "request": _request().model_dump(),
                "messages": [HumanMessage(content="我的订单到哪了")],
            }
        )

    output = asyncio.run(run())
    result = output["result"]

    assert result["answer"] == "最近有 2 笔订单，订单 O1001 已签收。"
    assert len(result["tool_trace"]) == 1
    trace = result["tool_trace"][0]
    assert trace["tool"] == "list_recent_orders"
    assert trace["status"] == "ok"
    assert "2 笔订单" in trace["result_summary"]


def test_tool_graph_marks_unknown_tool_as_error(monkeypatch):
    responses = [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "not_a_tool", "args": {}, "id": "call-1"}
            ],
        ),
        AIMessage(content="暂时无法查询。"),
    ]
    monkeypatch.setattr(
        "shopmind.agent.subgraphs.tool_service.ChatOpenAI",
        lambda **_kwargs: FakeToolModel(responses),
    )

    graph = build_tool_service_graph(OrderRepository(None), "u001")

    async def run():
        return await graph.ainvoke(
            {
                "request": _request().model_dump(),
                "messages": [HumanMessage(content="我的订单到哪了")],
            }
        )

    output = asyncio.run(run())
    trace = output["result"]["tool_trace"][0]

    assert trace["status"] == "error"
    assert "未知工具" in trace["result_summary"]
