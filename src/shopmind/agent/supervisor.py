"""Supervisor：意图路由、子 Agent 调用与结果合并。"""

import asyncio
from typing import Any

import structlog
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.agent.classifier import classify_with_llm
from shopmind.agent.errors import AgentNodeError, is_retryable, is_timeout
from shopmind.agent.state import CaseState
from shopmind.agent.subgraphs import (
    build_analyst_graph,
    build_service_graph,
    build_shopping_graph,
    build_tool_service_graph,
)
from shopmind.core.config import settings
from shopmind.repositories.analytics import AnalyticsRepository
from shopmind.repositories.catalog import CatalogRepository
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import AgentName, AgentRequest, AgentResult, Intent, Scope
from shopmind.services.analytics_agent import AnalyticsAgent
from shopmind.services.catalog import CatalogService
from shopmind.services.service_agent import ServiceAgent

logger = structlog.get_logger(__name__)

_AFTER_SALES_KEYWORDS = (
    "订单",
    "物流",
    "快递",
    "发货",
    "退货",
    "退款",
    "售后",
    "过敏",
    "投诉",
    "工单",
    "换货",
    "维修",
)
_PRE_SALES_KEYWORDS = (
    "推荐",
    "哪款",
    "买",
    "商品",
    "价格",
    "预算",
    "洗面奶",
    "洁面",
    "防晒",
    "精华",
    "面霜",
    "散粉",
    "键盘",
    "适合",
    "对比",
    "库存",
)
_STRONG_ANALYTICS_KEYWORDS = (
    "退款率",
    "gmv",
    "销售额",
    "订单量",
    "客单价",
    "品类",
    "类目",
    "趋势",
    "排名",
    "统计",
)
_ANALYTICS_KEYWORDS = (
    "退款率",
    "gmv",
    "销售额",
    "订单量",
    "客单价",
    "品类",
    "类目",
    "分析",
    "趋势",
    "排名",
    "统计",
)

_INTENT_AGENT = {
    Intent.PRE_SALES: AgentName.SHOPPING,
    Intent.AFTER_SALES: AgentName.SERVICE,
    Intent.ANALYTICS: AgentName.ANALYST,
}

_FAILURE_ANSWERS = {
    Intent.PRE_SALES: "商品检索暂时不可用，请稍后再试。",
    Intent.AFTER_SALES: "订单与售后查询暂时不可用，请稍后再试。",
    Intent.ANALYTICS: "经营分析暂时不可用，请稍后再试。",
}

_TOOL_HINTS = (
    "订单",
    "物流",
    "到哪",
    "上周",
    "昨天",
    "那个",
    "这单",
    "过敏",
    "退款",
    "退货",
    "换货",
    "投诉",
)


def _should_use_tools(request: AgentRequest) -> bool:
    """多步/模糊售后请求才走 LLM 工具调用；简单请求保留确定性路径。"""
    if not request.customer_id:
        return False
    message = request.message
    hits = sum(1 for keyword in _TOOL_HINTS if keyword in message)
    return hits >= 2 or len(message) >= 24


def classify(request: AgentRequest) -> list[Intent]:
    """先规则路由；角色只控制分析权限，不直接决定所有意图。"""
    message = request.message
    is_analyst = request.role == "analyst" or request.scope == Scope.ANALYST

    # 经营指标优先识别，但只有分析师能进入分析子图
    if any(keyword in message.lower() for keyword in _STRONG_ANALYTICS_KEYWORDS):
        return [Intent.ANALYTICS] if is_analyst else [Intent.UNKNOWN]

    intents: list[Intent] = []
    if any(keyword in message for keyword in _AFTER_SALES_KEYWORDS):
        intents.append(Intent.AFTER_SALES)
    if any(keyword in message for keyword in _PRE_SALES_KEYWORDS):
        intents.append(Intent.PRE_SALES)
    if intents:
        return intents
    if any(keyword in message.lower() for keyword in _ANALYTICS_KEYWORDS):
        return [Intent.ANALYTICS] if is_analyst else [Intent.UNKNOWN]
    return [Intent.UNKNOWN]


def _unknown_result(request: AgentRequest) -> AgentResult:
    is_analytics = any(
        keyword in request.message.lower() for keyword in _ANALYTICS_KEYWORDS
    )
    if is_analytics:
        answer = "经营分析只对运营端分析师开放；如果你要查商品或订单，我可以继续帮你。"
        handoff_suggested = False
    else:
        answer = (
            "抱歉，我暂时没理解你的问题。你可以再具体描述一下，"
            "或者转人工让客服帮你处理。"
        )
        handoff_suggested = True
    return AgentResult(
        agent=AgentName.SUPERVISOR,
        intent=Intent.UNKNOWN,
        answer=answer,
        confidence=0.3,
        handoff_suggested=handoff_suggested,
    )


def _fallback_result(intent: Intent, error: AgentNodeError) -> AgentResult:
    return AgentResult(
        agent=_INTENT_AGENT.get(intent, AgentName.SUPERVISOR),
        intent=intent,
        answer=_FAILURE_ANSWERS.get(intent, "这个子任务暂时不可用，请稍后再试。"),
        confidence=0.1,
        error_code=error.code,
        error_message=str(error)[:300],
    )


async def _invoke_subgraph(
    graph: CompiledStateGraph,
    request: AgentRequest,
    *,
    node: str,
    messages: list[Any] | None = None,
) -> AgentResult:
    """带超时与重试地执行一个子图；失败后抛出 AgentNodeError。"""
    attempts = settings.agent_max_retries + 1
    last_error: AgentNodeError | None = None

    payload: dict[str, Any] = {"request": request.model_dump()}
    if messages is not None:
        payload["messages"] = messages

    for attempt in range(attempts):
        try:
            output = await asyncio.wait_for(
                graph.ainvoke(payload),
                timeout=settings.agent_node_timeout_seconds,
            )
            return AgentResult.model_validate(output["result"])
        except Exception as exc:  # noqa: BLE001 - 统一转成节点错误
            timeout = is_timeout(exc)
            detail = f"{exc.__class__.__name__}: {exc}" if str(exc) else exc.__class__.__name__
            last_error = AgentNodeError(node, detail, timeout=timeout)
            logger.warning(
                "sub_agent_failed",
                node=node,
                attempt=attempt + 1,
                max_attempts=attempts,
                timeout=timeout,
                error=detail,
            )
            if attempt + 1 >= attempts or not is_retryable(exc):
                raise last_error from exc
            await asyncio.sleep(
                settings.agent_retry_backoff_seconds * (2**attempt)
            )

    assert last_error is not None
    raise last_error


def _merge(results: list[AgentResult]) -> AgentResult:
    if not results:
        return AgentResult(
            agent=AgentName.SUPERVISOR,
            intent=Intent.UNKNOWN,
            answer="暂时没有可用的结果，请稍后再试。",
            confidence=0.1,
        )
    if len(results) == 1:
        result = results[0]
        if result.agent == AgentName.SUPERVISOR:
            return result
        return result.model_copy(
            update={"agent": AgentName.SUPERVISOR, "handoff": [result.agent]}
        )

    labels = {
        AgentName.SHOPPING: "售前推荐",
        AgentName.SERVICE: "售后处理",
        AgentName.ANALYST: "经营分析",
    }
    sections = [
        f"【{labels.get(result.agent, result.agent.value)}】\n{result.answer}"
        for result in results
    ]
    citations = []
    seen: set[tuple[str, str | None, str | None]] = set()
    for result in results:
        for citation in result.citations:
            key = (citation.source, citation.ref, citation.title)
            if key not in seen:
                seen.add(key)
                citations.append(citation)

    pending = next(
        (result.pending_action for result in results if result.pending_action),
        None,
    )
    errors = [
        (result.error_code, result.error_message)
        for result in results
        if result.error_code
    ]
    return AgentResult(
        agent=AgentName.SUPERVISOR,
        intent=Intent.MIXED,
        answer="\n\n".join(sections),
        tool_trace=[
            trace for result in results for trace in result.tool_trace
        ],
        findings=[finding for result in results for finding in result.findings],
        citations=citations,
        pending_action=pending,
        confidence=min(result.confidence for result in results),
        handoff=[result.agent for result in results],
        handoff_suggested=any(
            result.handoff_suggested for result in results
        ),
        error_code=",".join(code for code, _ in errors) if errors else None,
        error_message=(
            "; ".join(message for _, message in errors if message) or None
        ),
    )


def build_supervisor(
    session: AsyncSession | None,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    shopping = build_shopping_graph(
        CatalogService(CatalogRepository(session))
    )
    service = build_service_graph(ServiceAgent(OrderRepository(session)))
    analyst = build_analyst_graph(
        AnalyticsAgent(AnalyticsRepository(session))
    )

    graphs = {
        Intent.PRE_SALES: ("shopping", shopping),
        Intent.AFTER_SALES: ("service", service),
        Intent.ANALYTICS: ("analyst", analyst),
    }

    async def route(state: CaseState) -> dict[str, Any]:
        request = AgentRequest.model_validate(state["request"])
        intents = classify(request)
        if intents == [Intent.UNKNOWN]:
            llm_intents = await classify_with_llm(request.message, request.scope)
            if llm_intents:
                intents = llm_intents

        results: list[dict[str, Any]] = []
        messages = state.get("messages", [])
        for intent in intents:
            entry = graphs.get(intent)
            if entry is None:
                results.append(_unknown_result(request).model_dump())
                continue

            node, graph = entry
            use_tools = (
                intent == Intent.AFTER_SALES
                and settings.agent_tool_calling_enabled
                and settings.has_api_key
                and bool(request.customer_id)
                and _should_use_tools(request)
            )
            try:
                if use_tools:
                    tool_graph = build_tool_service_graph(
                        OrderRepository(session), request.customer_id or ""
                    )
                    try:
                        result = await _invoke_subgraph(
                            tool_graph,
                            request,
                            node="service_tools",
                            messages=messages,
                        )
                    except AgentNodeError as exc:
                        # 工具调用失败/超时：回退到确定性售后链路
                        logger.warning(
                            "tool_calling_fallback",
                            code=exc.code,
                            error=str(exc),
                        )
                        result = await _invoke_subgraph(
                            graph,
                            request,
                            node=node,
                            messages=messages,
                        )
                else:
                    result = await _invoke_subgraph(
                        graph, request, node=node, messages=messages
                    )
            except AgentNodeError as exc:
                logger.error(
                    "sub_agent_unavailable", node=exc.node, code=exc.code
                )
                result = _fallback_result(intent, exc)
            except Exception as exc:  # noqa: BLE001 - 最后一道防线
                logger.exception("sub_agent_unexpected", intent=intent.value)
                result = _fallback_result(
                    intent, AgentNodeError(intent.value, str(exc))
                )
            results.append(result.model_dump())
        return {"results": results}

    async def merge(state: CaseState) -> dict[str, Any]:
        results = [AgentResult.model_validate(item) for item in state["results"]]
        return {"final": _merge(results).model_dump()}

    builder = StateGraph(CaseState)
    builder.add_node("route", route)
    builder.add_node("merge", merge)
    builder.add_edge(START, "route")
    builder.add_edge("route", "merge")
    builder.add_edge("merge", END)
    return builder.compile(checkpointer=checkpointer)
