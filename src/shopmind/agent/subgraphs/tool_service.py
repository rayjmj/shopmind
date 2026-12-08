"""LLM 工具调用子图（售后 PoC）。

LLM 只负责选择只读工具与填写参数；工具内部用闭包注入 `customer_id`，
写操作仍然不在这里执行。
"""

import json
import time
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph

from shopmind.agent.tools import build_service_tools
from shopmind.core.config import settings
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    Intent,
    ToolCallTrace,
)

_SYSTEM = (
    "你是 ShopMind 售后客服。你可以调用只读工具查询当前客户的订单、物流和政策。\n"
    "规则：\n"
    "1. 只能查询当前客户的数据，不要编造订单号或物流信息。\n"
    "2. 不确定是哪一笔订单时，先用 list_recent_orders 确认。\n"
    "3. 退款、补偿、转人工属于高风险动作，你只能建议，不能直接执行。\n"
    "4. 工具结果足够时，用简洁中文回答，并说明依据。"
)


class ToolServiceState(TypedDict, total=False):
    request: dict[str, Any]
    messages: Annotated[list[AnyMessage], add_messages]
    tool_trace: list[dict[str, Any]]
    result: dict[str, Any]


def _text_content(message: Any) -> str:
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    return str(content) if content else ""


def _summary(tool: str, raw: str) -> str:
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001 - 工具返回非 JSON 时直接截断
        return raw[:80]

    if tool == "list_recent_orders":
        return f"找到 {data.get('count', 0)} 笔订单"
    if tool == "get_shipment":
        if "error" in data:
            return str(data["error"])
        if "carrier" in data:
            return f"{data['carrier']} · {data['status']}"
        return str(data.get("message", "暂无物流记录"))
    if tool == "ask_policy":
        return f"命中 {data.get('count', 0)} 条政策"
    return raw[:80]


def build_tool_service_graph(
    repository: OrderRepository,
    customer_id: str,
) -> CompiledStateGraph:
    tools = build_service_tools(repository, customer_id)
    tool_map: dict[str, BaseTool] = {item.name: item for item in tools}
    model = ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        temperature=0,
    ).bind_tools(tools)

    async def call_model(state: ToolServiceState) -> dict[str, Any]:
        messages: list[AnyMessage] = list(state.get("messages") or [])
        if not messages and state.get("request"):
            request = AgentRequest.model_validate(state["request"])
            messages = [HumanMessage(content=request.message)]
        response = await model.ainvoke([SystemMessage(content=_SYSTEM), *messages])
        return {"messages": [response]}

    async def run_tools(state: ToolServiceState) -> dict[str, Any]:
        last = state["messages"][-1]
        calls = getattr(last, "tool_calls", None) or []
        traces: list[dict[str, Any]] = []
        tool_messages: list[ToolMessage] = []

        for call in calls:
            name = str(call.get("name") or "")
            args = dict(call.get("args") or {})
            tool_call_id = str(call.get("id") or "")
            started = time.perf_counter()
            tool = tool_map.get(name)
            status: Literal["ok", "error"] = "ok"

            if tool is None:
                raw = json.dumps({"error": f"未知工具：{name}"}, ensure_ascii=False)
                status = "error"
            else:
                try:
                    result = await tool.ainvoke(args)
                    raw = (
                        result
                        if isinstance(result, str)
                        else json.dumps(result, ensure_ascii=False, default=str)
                    )
                except Exception as exc:  # noqa: BLE001 - 工具错误回传给模型
                    raw = json.dumps(
                        {"error": str(exc)[:200]}, ensure_ascii=False
                    )
                    status = "error"

            traces.append(
                ToolCallTrace(
                    tool=name,
                    args=args,
                    status=status,
                    latency_ms=round((time.perf_counter() - started) * 1000, 1),
                    result_summary=_summary(name, raw),
                ).model_dump()
            )
            tool_messages.append(
                ToolMessage(
                    content=raw,
                    tool_call_id=tool_call_id,
                    name=name or None,
                    status="success" if status == "ok" else "error",
                )
            )

        return {
            "messages": tool_messages,
            "tool_trace": [*state.get("tool_trace", []), *traces],
        }

    def should_continue(state: ToolServiceState) -> str:
        last = state["messages"][-1] if state.get("messages") else None
        tool_calls = getattr(last, "tool_calls", None) or []
        if (
            tool_calls
            and len(state.get("tool_trace", [])) < settings.agent_max_tool_calls
        ):
            return "tools"
        return "finalize"

    async def finalize(state: ToolServiceState) -> dict[str, Any]:
        answer = ""
        for message in reversed(state.get("messages", [])):
            if isinstance(message, AIMessage) and not getattr(
                message, "tool_calls", None
            ):
                answer = _text_content(message).strip()
                if answer:
                    break

        if not answer:
            answer = (
                "我已经查询了相关信息，但还需要你补充订单号或具体问题，"
                "我再继续帮你。"
            )

        traces = [
            ToolCallTrace.model_validate(item)
            for item in state.get("tool_trace", [])
        ]
        result = AgentResult(
            agent=AgentName.SERVICE,
            intent=Intent.AFTER_SALES,
            answer=answer,
            confidence=0.78,
            tool_trace=traces,
        )
        return {"result": result.model_dump()}

    builder = StateGraph(ToolServiceState)
    builder.add_node("agent", call_model)
    builder.add_node("tools", run_tools)
    builder.add_node("finalize", finalize)
    builder.add_edge(START, "agent")
    builder.add_conditional_edges(
        "agent",
        should_continue,
        {"tools": "tools", "finalize": "finalize"},
    )
    builder.add_edge("tools", "agent")
    builder.add_edge("finalize", END)
    return builder.compile()


__all__ = ["build_tool_service_graph"]
