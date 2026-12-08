"""Supervisor 图状态。"""

from typing import Annotated, Any, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class CaseState(TypedDict, total=False):
    """一条会话案例：请求、历史、子 Agent 结果与最终答案。"""

    request: dict[str, Any]
    messages: Annotated[list[AnyMessage], add_messages]
    results: list[dict[str, Any]]
    final: dict[str, Any]
