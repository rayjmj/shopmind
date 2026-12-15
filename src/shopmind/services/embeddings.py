"""Embedding 提供方：云端 OpenAI 兼容接口 + 本地 hashing embedding 兜底。

- `embedding_provider=auto`：云端有密钥（或本地 vLLM/Ollama 服务）时走 /v1/embeddings；
  否则使用确定性的 hashing embedding，保证离线 / CI 也能跑通混合检索。
- 所有 provider 都实现同一异步接口，HybridRetriever 不感知差异。
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Protocol

from pydantic import SecretStr

from shopmind.core.config import settings
from shopmind.core.llm import effective_api_key, effective_base_url

_WORD_RE = re.compile(r"[a-z0-9_]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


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


class EmbeddingProvider(Protocol):
    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class HashingEmbeddings:
    """离线兜底向量：零依赖、确定性，适合演示语料与单测。"""

    def __init__(self, dim: int | None = None) -> None:
        self._dim = dim or settings.embedding_dim

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [hashing_embedding(text, self._dim) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return hashing_embedding(text, self._dim)


class OpenAICompatEmbeddings:
    """OpenAI 兼容 /embeddings：OpenAI、DeepSeek 兼容网关、vLLM、Ollama 均可。"""

    def __init__(self, model: str | None = None) -> None:
        from langchain_openai import OpenAIEmbeddings

        self._model = model or settings.embedding_model
        self._client = OpenAIEmbeddings(
            model=self._model,
            api_key=SecretStr(effective_api_key()),
            base_url=effective_base_url(),
        )

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self._client.aembed_documents(list(texts))

    async def embed_query(self, text: str) -> list[float]:
        return await self._client.aembed_query(text)


def get_embedding_provider(provider: str | None = None) -> EmbeddingProvider:
    name = (provider or settings.embedding_provider or "auto").strip().lower()
    # auto / hash：默认走零依赖的本地哈希向量（DeepSeek 等聊天网关通常没有
    # /embeddings 端点，不能因为“配了 LLM”就误调）。只有显式 openai 才走远端。
    if name == "openai" and settings.has_llm:
        return OpenAICompatEmbeddings()
    return HashingEmbeddings()


__all__ = [
    "EmbeddingProvider",
    "HashingEmbeddings",
    "OpenAICompatEmbeddings",
    "cosine_similarity",
    "get_embedding_provider",
    "hashing_embedding",
    "text_features",
]
