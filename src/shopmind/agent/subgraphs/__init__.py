"""领域子图：每个子图只负责一类任务，由 Supervisor 调用。"""

from shopmind.agent.subgraphs.analyst import build_analyst_graph
from shopmind.agent.subgraphs.service import build_service_graph
from shopmind.agent.subgraphs.shopping import build_shopping_graph
from shopmind.agent.subgraphs.tool_service import build_tool_service_graph

__all__ = [
    "build_analyst_graph",
    "build_service_graph",
    "build_shopping_graph",
    "build_tool_service_graph",
]
