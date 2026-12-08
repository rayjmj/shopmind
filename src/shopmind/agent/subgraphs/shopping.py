"""售前子图：商品搜索与推荐。"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from shopmind.schemas import AgentRequest
from shopmind.services.catalog import CatalogService


class SubState(TypedDict, total=False):
    request: dict[str, Any]
    result: dict[str, Any]


def build_shopping_graph(service: CatalogService) -> CompiledStateGraph:
    async def run(state: SubState) -> dict[str, Any]:
        request = AgentRequest.model_validate(state["request"])
        result = await service.recommend(request)
        return {"result": result.model_dump()}

    builder = StateGraph(SubState)
    builder.add_node("shopping", run)
    builder.add_edge(START, "shopping")
    builder.add_edge("shopping", END)
    return builder.compile()
