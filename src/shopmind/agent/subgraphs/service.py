"""售后子图：订单、物流、政策与待审批动作。"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from shopmind.schemas import AgentRequest
from shopmind.services.service_agent import ServiceAgent


class SubState(TypedDict, total=False):
    request: dict[str, Any]
    result: dict[str, Any]


def build_service_graph(service: ServiceAgent) -> CompiledStateGraph:
    async def run(state: SubState) -> dict[str, Any]:
        request = AgentRequest.model_validate(state["request"])
        result = await service.handle(request)
        return {"result": result.model_dump()}

    builder = StateGraph(SubState)
    builder.add_node("service", run)
    builder.add_edge(START, "service")
    builder.add_edge("service", END)
    return builder.compile()
