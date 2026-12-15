"""通义 text-embedding-v4 provider 单测：用 httpx.MockTransport，不发出真实网络请求。"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest
from pydantic import SecretStr

from shopmind.core.config import settings
from shopmind.services import embeddings as embedding_module
from shopmind.services.embeddings import (
    EmbeddingError,
    HashingEmbeddings,
    TongyiEmbeddings,
    get_embedding_provider,
    resolve_embedding_provider,
)


def _make(handler, **kwargs) -> TongyiEmbeddings:
    params = {
        "api_key": "test-key",
        "base_url": "https://dashscope.example/compatible-mode/v1",
        "model": "text-embedding-v4",
        "dim": 1024,
        "batch_size": 2,
        "max_retries": 1,
        "timeout": 5.0,
        "transport": httpx.MockTransport(handler),
    }
    params.update(kwargs)
    return TongyiEmbeddings(**params)


def test_embed_documents_splits_batches_sends_strings_and_preserves_order():
    calls: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append(body)
        # 故意打乱返回顺序，验证按 index 重新排序
        data = [
            {"index": i, "embedding": [float(len(body["input"])) + i / 10.0] * body["dimensions"]}
            for i in range(len(body["input"]))
        ]
        return httpx.Response(
            200, json={"data": list(reversed(data)), "usage": {"total_tokens": 6}}
        )

    async def scenario():
        provider = _make(handler)
        try:
            texts = ["退货运费谁承担", "化妆品过敏怎么办", "退款多久到账"]
            vectors = await provider.embed_documents(texts)
            single = await provider.embed_query("退款时效")
            await provider.embed_documents([])
        finally:
            await provider.aclose()
        return vectors, single, provider.dimension, provider.name, provider.model

    vectors, single, dimension, name, model = asyncio.run(scenario())
    # 3 条文本、batch_size=2 → 2 次请求（2 条 + 1 条），随后 embed_query 再 1 次
    assert [len(c["input"]) for c in calls] == [2, 1, 1]
    assert calls[0]["model"] == "text-embedding-v4"
    assert calls[0]["dimensions"] == 1024
    assert all(isinstance(item, str) for c in calls for item in c["input"])
    assert calls[0]["encoding_format"] == "float"
    assert len(vectors) == 3 and all(len(v) == 1024 for v in vectors)
    # 返回顺序按 index 重排：第一条来自 index 0
    assert vectors[0][0] == pytest.approx(2.0)
    assert vectors[1][0] == pytest.approx(2.1)
    assert vectors[2][0] == pytest.approx(1.0)
    assert single[0] == pytest.approx(1.0) and len(single) == 1024
    assert dimension == 1024 and name == "tongyi" and model == "text-embedding-v4"


def test_embedding_sends_bearer_token_and_custom_endpoint():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.5] * 1024}]})

    async def scenario():
        provider = _make(handler)
        try:
            await provider.embed_query("你好")
        finally:
            await provider.aclose()

    asyncio.run(scenario())
    assert str(seen[0].url) == "https://dashscope.example/compatible-mode/v1/embeddings"
    assert seen[0].headers["authorization"] == "Bearer test-key"


def test_retries_on_rate_limit_then_succeeds(monkeypatch):
    calls = {"n": 0}
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "rate limited"})
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 1024}]})

    monkeypatch.setattr(embedding_module.asyncio, "sleep", fake_sleep)

    async def scenario():
        provider = _make(handler)
        try:
            return await provider.embed_query("限流测试")
        finally:
            await provider.aclose()

    vector = asyncio.run(scenario())
    assert len(vector) == 1024 and calls["n"] == 2
    assert sleeps == [0.5]


def test_retries_exhausted_and_bad_dimension_raise_embedding_error(monkeypatch):
    async def no_sleep(_seconds: float) -> None:
        return None

    monkeypatch.setattr(embedding_module.asyncio, "sleep", no_sleep)

    def unavailable(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="upstream unavailable")

    def wrong_dim(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 8}]})

    def wrong_count(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1] * 1024}]})

    async def scenario(handler, texts):
        provider = _make(handler)
        try:
            await provider.embed_documents(texts)
        finally:
            await provider.aclose()

    with pytest.raises(EmbeddingError, match="重试耗尽"):
        asyncio.run(scenario(unavailable, ["a"]))
    with pytest.raises(EmbeddingError, match="重试耗尽"):
        asyncio.run(scenario(wrong_dim, ["a"]))
    with pytest.raises(EmbeddingError, match="重试耗尽"):
        asyncio.run(scenario(wrong_count, ["a", "b"]))


def test_missing_api_key_raises_embedding_error():
    with pytest.raises(EmbeddingError, match="DASHSCOPE_API_KEY"):
        _make(lambda request: httpx.Response(200), api_key="   ")


def test_provider_selection_prefers_tongyi_only_when_explicit_and_key_present(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "auto")
    monkeypatch.setattr(settings, "dashscope_api_key", SecretStr("test-key"))
    assert isinstance(get_embedding_provider(), HashingEmbeddings)
    assert resolve_embedding_provider() == "hash"

    monkeypatch.setattr(settings, "embedding_provider", "tongyi")
    provider = get_embedding_provider()
    try:
        assert isinstance(provider, TongyiEmbeddings)
        assert provider.dimension == settings.tongyi_embedding_dim == 1024
        assert provider.model == settings.dashscope_embedding_model
    finally:
        asyncio.run(provider.aclose())
    assert resolve_embedding_provider() == "tongyi"
    assert resolve_embedding_provider("dashscope") == "tongyi"


def test_tongyi_without_key_falls_back_to_hashing(monkeypatch):
    monkeypatch.setattr(settings, "embedding_provider", "tongyi")
    monkeypatch.setattr(settings, "dashscope_api_key", None)
    assert isinstance(get_embedding_provider(), HashingEmbeddings)
    assert resolve_embedding_provider() == "hash"
