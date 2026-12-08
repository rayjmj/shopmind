"""经营分析子图：受限指标查询。"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from shopmind.schemas import AgentRequest
from shopmind.services.analytics_agent import AnalyticsAgent


class SubState(TypedDict, total=False):
    request: dict[str, Any]
    result: dict[str, Any]


def build_analyst_graph(service: AnalyticsAgent) -> CompiledStateGraph:
    async def run(state: SubState) -> dict[str, Any]:
        request = AgentRequest.model_validate(state["request"])
        result = await service.handle(request)
        return {"result": result.model_dump()}

    builder = StateGraph(SubState)
    builder.add_node("analyst", run)
    builder.add_edge(START, "analyst")
    builder.add_edge("analyst", END)
    return builder.compile()
