"""Embedding 提供方：通义（阿里云百炼 OpenAI 兼容 /embeddings）+ OpenAI 兼容 + 本地哈希兜底。

- `embedding_provider=tongyi|dashscope|qwen`：走百炼 text-embedding-v4（需 DASHSCOPE_API_KEY）；
- `embedding_provider=openai`：走通用 OpenAI 兼容 /embeddings（vLLM、Ollama 等）；
- `auto|hash`（默认）：确定性 hashing embedding，零依赖、无网络，用于离线 / CI。

所有 provider 都实现同一异步接口（embed_documents / embed_query + dimension），
HybridRetriever、Milvus 知识库入库与检索都只依赖这个协议。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import re
from collections.abc import Sequence
from typing import Any, Protocol

import httpx
from pydantic import SecretStr

from shopmind.core.config import settings
from shopmind.core.llm import effective_api_key, effective_base_url

logger = logging.getLogger(__name__)

_WORD_RE = re.compile(r"[a-z0-9_]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")

TONGYI_PROVIDER_NAMES = frozenset({"tongyi", "dashscope", "qwen", "aliyun"})


def text_features(text: str) -> list[str]:
    """把文本拆成特征：英文/数字词 + 中文单字 + 中文二元组（配合哈希向量）。"""
    lowered = text.lower()
    features: list[str] = _WORD_RE.findall(lowered)
    for run in _CJK_RUN_RE.findall(lowered):
        features.extend(run)
        features.extend(run[i : i + 2] for i in range(len(run) - 1))
    return features or ["<empty>"]


def hashing_embedding(text: str, dim: int | None = None) -> list[float]:
    """特征哈希到固定维度并做 L2 归一化；同义词不相似但词面重叠可知。"""
    size = dim or settings.embedding_dim
    vector = [0.0] * size
    for feature in text_features(text):
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % size
        sign = 1.0 if (value >> 8) & 1 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(item * item for item in vector))
    if norm == 0.0:
        return vector
    return [item / norm for item in vector]


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return float(sum(a * b for a, b in zip(left, right, strict=True)))


class EmbeddingError(RuntimeError):
    """远端 Embedding 调用失败（缺密钥、HTTP 错误或返回结构异常）。"""


class EmbeddingProvider(Protocol):
    @property
    def dimension(self) -> int: ...

    @property
    def name(self) -> str: ...

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class HashingEmbeddings:
    """离线兜底向量：零依赖、确定性，适合演示语料与单测（不是真语义向量）。"""

    name = "hash"
    model = "blake2b-hashing"

    def __init__(self, dim: int | None = None) -> None:
        self._dim = dim or settings.embedding_dim

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [hashing_embedding(text, self._dim) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return hashing_embedding(text, self._dim)


class OpenAICompatEmbeddings:
    """OpenAI 兼容 /embeddings：OpenAI、兼容网关、vLLM、Ollama 均可。"""

    name = "openai"

    def __init__(self, model: str | None = None, dim: int | None = None) -> None:
        from langchain_openai import OpenAIEmbeddings

        self.model = model or settings.embedding_model
        self._dim = dim or settings.embedding_dim
        self._client = OpenAIEmbeddings(
            model=self.model,
            api_key=SecretStr(effective_api_key()),
            base_url=effective_base_url(),
        )

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self._client.aembed_documents(list(texts))

    async def embed_query(self, text: str) -> list[float]:
        return await self._client.aembed_query(text)


class TongyiEmbeddings:
    """通义 Embedding（阿里云百炼 OpenAI 兼容接口）：text-embedding-v4。

    为什么不用 OpenAIEmbeddings 客户端：后者默认用 tiktoken 把文本转成 token 数组再发送，
    百炼兼容接口只接受字符串数组。这里直接用 httpx 按批（默认 10 条/批）调用，
    显式传 `dimensions`，对 429/5xx 做指数退避重试。
    """

    name = "tongyi"

    def __init__(
        self,
        model: str | None = None,
        dim: int | None = None,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        batch_size: int | None = None,
        max_retries: int = 2,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.model = model or settings.dashscope_embedding_model
        self._dim = dim or settings.tongyi_embedding_dim
        raw_key = api_key if api_key is not None else (
            settings.dashscope_api_key.get_secret_value()
            if settings.dashscope_api_key
            else ""
        )
        if not raw_key.strip():
            raise EmbeddingError("缺少 DASHSCOPE_API_KEY：无法使用通义 Embedding")
        self._api_key = raw_key.strip()
        base = (base_url or settings.dashscope_base_url).rstrip("/")
        self._url = base if base.endswith("/embeddings") else f"{base}/embeddings"
        self._batch_size = batch_size or settings.embedding_batch_size
        self._max_retries = max_retries
        self._client = httpx.AsyncClient(
            timeout=timeout, transport=transport
        )

    @property
    def dimension(self) -> int:
        return self._dim

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        payload: dict[str, Any] = {
            "model": self.model,
            "input": list(texts),
            "dimensions": self._dim,
            "encoding_format": "float",
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = await self._client.post(
                    self._url, json=payload, headers=headers
                )
                if response.status_code == 429 or response.status_code >= 500:
                    raise EmbeddingError(
                        f"通义 Embedding 暂时不可用：HTTP {response.status_code}"
                    )
                if response.status_code >= 400:
                    raise EmbeddingError(
                        f"通义 Embedding 调用失败：HTTP {response.status_code} "
                        f"{response.text[:200]}"
                    )
                body = response.json()
                rows = sorted(body.get("data", []), key=lambda item: item.get("index", 0))
                vectors = [list(map(float, row["embedding"])) for row in rows]
                if len(vectors) != len(texts) or any(
                    len(vector) != self._dim for vector in vectors
                ):
                    raise EmbeddingError(
                        f"通义 Embedding 返回异常：期望 {len(texts)} 条 / {self._dim} 维，"
                        f"实际 {len(vectors)} 条 / "
                        f"{len(vectors[0]) if vectors else 0} 维"
                    )
                return vectors
            except Exception as exc:  # noqa: BLE001 - 统一包装并重试
                last_error = exc
                logger.warning(
                    "tongyi_embedding_retry", extra={"attempt": attempt, "error": str(exc)[:200]}
                )
                if attempt < self._max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
        raise EmbeddingError(f"通义 Embedding 重试耗尽：{last_error}") from last_error

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors.extend(await self._embed_batch(batch))
        return vectors

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed_batch([text]))[0]


def resolve_embedding_provider(provider: str | None = None) -> str:
    """解析实际生效的 provider 名称（不创建客户端）。"""
    name = (provider or settings.embedding_provider or "auto").strip().lower()
    if name in TONGYI_PROVIDER_NAMES:
        return "tongyi" if settings.has_dashscope_key else "hash"
    if name == "openai" and settings.has_llm:
        return "openai"
    return "hash"


def get_embedding_provider(provider: str | None = None) -> EmbeddingProvider:
    name = (provider or settings.embedding_provider or "auto").strip().lower()
    # auto / hash：默认走零依赖的本地哈希向量（DeepSeek 等聊天网关通常没有
    # /embeddings 端点，不能因为“配了 LLM”就误调）。通义需显式配置并有百炼密钥。
    if name in TONGYI_PROVIDER_NAMES:
        if settings.has_dashscope_key:
            return TongyiEmbeddings()
        logger.warning("dashscope_api_key_missing_fallback_to_hash")
        return HashingEmbeddings()
    if name == "openai" and settings.has_llm:
        return OpenAICompatEmbeddings()
    return HashingEmbeddings()


__all__ = [
    "EmbeddingError",
    "EmbeddingProvider",
    "HashingEmbeddings",
    "OpenAICompatEmbeddings",
    "TongyiEmbeddings",
    "cosine_similarity",
    "get_embedding_provider",
    "hashing_embedding",
    "resolve_embedding_provider",
    "text_features",
]
