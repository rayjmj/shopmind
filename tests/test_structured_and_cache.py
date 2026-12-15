"""结构化输出、意图分类修复/缓存、用量成本测试。"""

import asyncio

import pytest
from langchain_core.messages import AIMessage

from shopmind.agent.classifier import IntentPlan, classify_with_llm, validate_intent_plan
from shopmind.agent.structured import (
    StructuredOutputError,
    extract_json_object,
    parse_model_output,
)
from shopmind.core.config import settings
from shopmind.schemas import Intent, Scope
from shopmind.services.cache import TTLCache, get_intent_cache
from shopmind.services.usage import estimate_cost_usd, extract_token_usage, merge_usage


def test_extract_json_from_fence_and_prose():
    fenced = '好的：\n```json\n{"intents": ["after_sales"]}\n```\n'
    assert extract_json_object(fenced) == {"intents": ["after_sales"]}
    assert extract_json_object('说明文字 {"intents": []} 结尾') == {"intents": []}


def test_invalid_json_raises():
    with pytest.raises(StructuredOutputError):
        extract_json_object("这里没有 JSON")
    with pytest.raises(StructuredOutputError):
        extract_json_object("[1, 2]")


def test_parse_model_output_validates_schema():
    plan = parse_model_output(IntentPlan, '{"intents": ["after_sales"]}')
    assert plan.intents == [Intent.AFTER_SALES]
    with pytest.raises(StructuredOutputError):
        parse_model_output(IntentPlan, '{"intents": ["not_an_intent"]}')
    with pytest.raises(StructuredOutputError):
        parse_model_output(IntentPlan, '{"intents": "after_sales"}')
    # 字段缺失时按默认空列表处理（交由规则路由兜底），不算脏数据
    assert parse_model_output(IntentPlan, "{}").intents == []


def test_validate_intent_plan_filters_scope():
    plan = IntentPlan(intents=[Intent.PRE_SALES, Intent.ANALYTICS, Intent.PRE_SALES])
    assert validate_intent_plan(plan, Scope.CONSUMER) == [Intent.PRE_SALES]
    assert validate_intent_plan({"intents": ["analytics"]}, Scope.CONSUMER) is None
    assert validate_intent_plan({"intents": ["analytics"]}, Scope.ANALYST) == [Intent.ANALYTICS]
    assert validate_intent_plan(IntentPlan(intents=[]), Scope.ANALYST) is None


def test_ttl_cache_expires_and_respects_capacity(monkeypatch):
    monkeypatch.setattr(settings, "llm_cache_ttl_seconds", 60)
    cache = TTLCache(max_items=2)
    cache.set("k1", "v1")
    cache.set("k2", "v2")
    cache.set("k3", "v3")
    assert cache.get("k1") is None  # LRU 淘汰最久未使用
    assert cache.get("k2") == "v2"
    stats = cache.stats()
    assert stats["hits"] == 1 and stats["misses"] == 1 and stats["size"] == 2
    monkeypatch.setattr(settings, "llm_cache_ttl_seconds", 0)
    assert cache.get("k3") is None
    cache.set("k4", "v4")
    assert cache.stats()["size"] == 2


def test_usage_merge_and_cost_estimate():
    msg = AIMessage(
        content="hi",
        usage_metadata={"input_tokens": 1000, "output_tokens": 500, "total_tokens": 1500},
    )
    usage = merge_usage(None, msg, model="deepseek-chat")
    assert usage["prompt_tokens"] == 1000 and usage["completion_tokens"] == 500
    assert usage["total_tokens"] == 1500 and usage["llm_calls"] == 1
    assert usage["cost_usd"] == pytest.approx(estimate_cost_usd("deepseek-chat", 1000, 500))
    assert usage["cost_usd"] > 0
    usage = merge_usage(
        usage,
        AIMessage(
            content="x",
            usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
        ),
        model="deepseek-chat",
    )
    assert usage["llm_calls"] == 2 and usage["prompt_tokens"] == 1010
    assert merge_usage(None, msg, model="qwen2.5:7b")["cost_usd"] == 0.0
    assert merge_usage(None, msg, model="deepseek-chat-v3")["cost_usd"] > 0


def test_extract_usage_from_response_metadata():
    msg = AIMessage(
        content="x",
        response_metadata={"token_usage": {"prompt_tokens": 10, "completion_tokens": 4}},
    )
    assert extract_token_usage(msg) == (10, 4)
    assert extract_token_usage(AIMessage(content="no usage")) == (0, 0)


def test_classifier_repairs_invalid_json_then_caches(monkeypatch):
    calls: list[int] = []

    class FakeModel:
        async def ainvoke(self, messages):  # noqa: ANN001, ANN201
            calls.append(1)
            if len(calls) == 1:
                return AIMessage(content="抱歉，这个我判断不了")
            return AIMessage(content='{"intents": ["after_sales"]}')

    monkeypatch.setattr("shopmind.agent.classifier.ChatOpenAI", lambda **_kwargs: FakeModel())
    monkeypatch.setattr(settings, "llm_provider", "vllm", raising=False)

    first = asyncio.run(classify_with_llm("我的包裹怎么还没到", Scope.CONSUMER))
    assert first == [Intent.AFTER_SALES] and len(calls) == 2
    second = asyncio.run(classify_with_llm("我的包裹怎么还没到", Scope.CONSUMER))
    assert second == [Intent.AFTER_SALES] and len(calls) == 2  # 命中缓存，不再调模型
    assert get_intent_cache().stats()["hits"] >= 1


def test_classifier_returns_none_when_repair_still_fails(monkeypatch):
    class BadModel:
        async def ainvoke(self, _messages):  # noqa: ANN001, ANN201
            return AIMessage(content="still not json")

    monkeypatch.setattr("shopmind.agent.classifier.ChatOpenAI", lambda **_kwargs: BadModel())
    monkeypatch.setattr(settings, "llm_provider", "vllm", raising=False)
    assert asyncio.run(classify_with_llm("退货运费谁出", Scope.CONSUMER)) is None


def test_classifier_never_returns_analytics_for_consumer(monkeypatch):
    class AnalyticsModel:
        async def ainvoke(self, _messages):  # noqa: ANN001, ANN201
            return AIMessage(content='{"intents": ["analytics"]}')

    monkeypatch.setattr("shopmind.agent.classifier.ChatOpenAI", lambda **_kwargs: AnalyticsModel())
    monkeypatch.setattr(settings, "llm_provider", "vllm", raising=False)
    assert asyncio.run(classify_with_llm("帮我看一下最近的退货", Scope.CONSUMER)) is None
