"""意图分类：规则优先，LLM 兜底（JSON 输出 + Pydantic Schema 校验 + 修复重试 + TTL 缓存）。"""

from __future__ import annotations

import logging

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr

from shopmind.agent.structured import StructuredOutputError, parse_model_output, schema_hint
from shopmind.core.config import settings
from shopmind.core.llm import effective_api_key, effective_base_url, effective_model
from shopmind.schemas import Intent, Scope
from shopmind.services.cache import cache_key, get_intent_cache

logger = logging.getLogger(__name__)


class IntentPlan(BaseModel):
    """LLM 分类器的严格输出契约。"""

    intents: list[Intent] = Field(default_factory=list)


_SYSTEM = (
    "你是电商助手的意图分类器。只输出一个 JSON 对象，不要输出解释或 Markdown。\n"
    "可用意图：pre_sales（售前商品咨询/推荐/对比）、after_sales（售后：订单、物流、退货退款、投诉）、"
    "analytics（经营分析：销量、退款率、库存、客户）；scope=consumer 时绝不能输出 analytics。\n"
    "输出必须严格符合以下 JSON Schema 摘要：" + schema_hint(IntentPlan) + "\n"
    '示例：{"intents": ["after_sales"]} 或 {"intents": ["pre_sales", "after_sales"]}'
)
_REPAIR_CONTENT = (
    "上一次输出没有通过 JSON Schema 校验（{error}）。请只重新输出合法 JSON 对象，"
    '形如 {{"intents": ["pre_sales", "after_sales"]}}，不要任何解释。'
)
_ALLOWED = (Intent.PRE_SALES, Intent.AFTER_SALES, Intent.ANALYTICS)


def _allowed_for_scope(scope: Scope) -> set[Intent]:
    allowed = set(_ALLOWED)
    if scope == Scope.CONSUMER:
        allowed.discard(Intent.ANALYTICS)
    return allowed


def validate_intent_plan(
    payload: IntentPlan | dict[str, object], scope: Scope
) -> list[Intent] | None:
    """Schema 校验后的语义过滤：去掉越权意图、去重，无有效意图时返回 None 交回规则路由。"""
    plan = payload if isinstance(payload, IntentPlan) else IntentPlan.model_validate(payload)
    allowed = _allowed_for_scope(scope)
    intents = [intent for intent in plan.intents if intent in allowed]
    deduped = list(dict.fromkeys(intents))
    return deduped or None


def _message_text(message: object) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    return str(content)


async def classify_with_llm(message: str, scope: Scope) -> list[Intent] | None:
    """模型可用时做语义分类；任何失败都返回 None 让规则路由兜底，绝不抛出。"""
    if not settings.has_llm:
        return None
    cache = get_intent_cache()
    model_name = effective_model()
    key = cache_key("intent", settings.llm_provider, model_name, str(scope), message.strip())
    cached = cache.get(key)
    if cached is not None:
        return list(cached)

    try:
        model = ChatOpenAI(
            model=model_name,
            api_key=SecretStr(effective_api_key()),
            base_url=effective_base_url(),
            temperature=0,
        )
        prompt: list[BaseMessage] = [SystemMessage(content=_SYSTEM), HumanMessage(content=message)]
        reply = await model.ainvoke(prompt)
        text = _message_text(reply)
        try:
            intents = validate_intent_plan(parse_model_output(IntentPlan, text), scope)
        except StructuredOutputError as first_error:
            logger.warning(
                "intent_plan_invalid_output: %s; retrying with repair prompt", first_error
            )
            repair_prompt = [
                *prompt,
                AIMessage(content=text),
                HumanMessage(content=_REPAIR_CONTENT.format(error=str(first_error)[:120])),
            ]
            repaired = await model.ainvoke(repair_prompt)
            intents = validate_intent_plan(
                parse_model_output(IntentPlan, _message_text(repaired)), scope
            )
    except StructuredOutputError as exc:
        logger.warning("intent_classifier_invalid_output: %s", exc)
        return None
    except Exception:
        logger.exception("intent_classifier_failed")
        return None

    if intents:
        cache.set(key, intents)
        return list(intents)
    return None


__all__ = ["IntentPlan", "classify_with_llm", "validate_intent_plan"]
