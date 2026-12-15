"""混合检索：BM25 稀疏召回 + 稠密向量召回 → RRF 融合 → 轻量 Rerank。

- 稀疏通道：纯 Python BM25（中文按单字 + 二元组切分），对精确词（政策名、退款时效）敏感；
- 稠密通道：Embedding 余弦相似度（云端 /embeddings 或离线 hashing embedding）；
- 融合：Reciprocal Rank Fusion（k=60），避免两路分数量纲不一致；
- 重排：词项覆盖率 0.6 + 向量余弦 0.4 的轻量 Rerank，无需额外 cross-encoder 服务。

输出带每条候选的 keyword_score / vector_score / rerank_score，便于评测与排障。
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from shopmind.core.config import settings
from shopmind.services.embeddings import (
    EmbeddingProvider,
    cosine_similarity,
    get_embedding_provider,
)

logger = logging.getLogger(__name__)

_WORD_RE = re.compile(r"[a-z0-9_]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    """英文/数字词 + 中文单字 + 中文二元组，用于 BM25 与词项覆盖率。"""
    lowered = text.lower()
    tokens: list[str] = _WORD_RE.findall(lowered)
    for run in _CJK_RUN_RE.findall(lowered):
        tokens.extend(run)
        tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    return tokens


class BM25Index:
    def __init__(
        self,
        documents: Mapping[str, str],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self._k1 = k1
        self._b = b
        self._documents: dict[str, str] = dict(documents)
        self._term_freqs: dict[str, Counter[str]] = {}
        self._lengths: dict[str, int] = {}
        self._df: Counter[str] = Counter()
        total_length = 0
        for doc_id, text in self._documents.items():
            tokens = tokenize(text)
            freqs = Counter(tokens)
            self._term_freqs[doc_id] = freqs
            self._lengths[doc_id] = len(tokens)
            total_length += len(tokens)
            self._df.update(freqs.keys())
        self._avg_len = (total_length / len(self._documents)) if self._documents else 0.0

    def _idf(self, term: str) -> float:
        total = len(self._documents)
        df = self._df.get(term, 0)
        return math_log((total - df + 0.5) / (df + 0.5) + 1.0)

    def search(self, query: str, top_k: int = 5) -> list[tuple[str, float]]:
        if not self._documents or top_k <= 0:
            return []
        query_terms = [term for term in tokenize(query) if term in self._df]
        scores: list[tuple[str, float]] = []
        for doc_id, freqs in self._term_freqs.items():
            length = self._lengths[doc_id]
            score = 0.0
            for term in query_terms:
                tf = freqs.get(term, 0)
                if tf == 0:
                    continue
                denom = tf + self._k1 * (
                    1.0 - self._b + self._b * (length / self._avg_len if self._avg_len else 1.0)
                )
                score += self._idf(term) * (tf * (self._k1 + 1.0)) / denom
            if score > 0.0:
                scores.append((doc_id, score))
        scores.sort(key=lambda item: (-item[1], item[0]))
        return scores[:top_k]


def math_log(value: float) -> float:
    import math

    return math.log(value)


def rrf_fuse(
    rankings: Sequence[Sequence[str]],
    *,
    k: int = 60,
    weights: Sequence[float] | None = None,
) -> list[tuple[str, float]]:
    """Reciprocal Rank Fusion：score(doc) = Σ weight_i / (k + rank_i(doc))。"""
    if not rankings:
        return []
    fused: dict[str, float] = {}
    for index, ranking in enumerate(rankings):
        weight = weights[index] if weights and index < len(weights) else 1.0
        for rank, doc_id in enumerate(ranking, start=1):
            fused[doc_id] = fused.get(doc_id, 0.0) + weight / (k + rank)
    return sorted(fused.items(), key=lambda item: (-item[1], item[0]))


def term_coverage(query: str, document: str) -> float:
    """查询词项被文档覆盖的比例（去重后的 token 集合）。"""
    query_terms = set(tokenize(query))
    if not query_terms:
        return 0.0
    doc_terms = set(tokenize(document))
    return len(query_terms & doc_terms) / len(query_terms)


@dataclass
class HybridHit:
    id: str
    document: dict[str, Any]
    score: float = 0.0
    rerank_score: float = 0.0
    keyword_score: float = 0.0
    vector_score: float = 0.0
    retriever: str = "hybrid"
    meta: dict[str, Any] = field(default_factory=dict)


def _default_text(document: Mapping[str, Any], fields: Iterable[str]) -> str:
    parts: list[str] = []
    for name in fields:
        value = document.get(name)
        if isinstance(value, (list, tuple)):
            parts.extend(str(item) for item in value)
        elif value is not None:
            parts.append(str(value))
    return " ".join(parts)


class HybridRetriever:
    def __init__(
        self,
        documents: Sequence[Mapping[str, Any]],
        *,
        id_field: str = "id",
        text_fields: Iterable[str] = ("title", "content", "tags"),
        embeddings: EmbeddingProvider | None = None,
        candidate_k: int = 8,
        rrf_k: int = 60,
        rerank_weight_keyword: float = 0.6,
        rerank_weight_vector: float = 0.4,
    ) -> None:
        self._id_field = id_field
        self._documents: dict[str, dict[str, Any]] = {}
        texts: dict[str, str] = {}
        for document in documents:
            doc_id = str(document[id_field])
            self._documents[doc_id] = dict(document)
            texts[doc_id] = _default_text(document, text_fields)
        self._texts = texts
        self._bm25 = BM25Index(texts)
        self._embeddings = embeddings or get_embedding_provider()
        self._candidate_k = candidate_k
        self._rrf_k = rrf_k
        self._w_keyword = rerank_weight_keyword
        self._w_vector = rerank_weight_vector
        self._doc_vectors: dict[str, list[float]] | None = None

    @property
    def documents(self) -> dict[str, dict[str, Any]]:
        return self._documents

    async def _ensure_vectors(self) -> dict[str, list[float]]:
        if self._doc_vectors is None:
            doc_ids = list(self._documents)
            vectors = await self._embeddings.embed_documents(
                [self._texts[doc_id] for doc_id in doc_ids]
            )
            self._doc_vectors = dict(zip(doc_ids, vectors, strict=True))
        return self._doc_vectors

    async def search(
        self,
        query: str,
        *,
        top_k: int | None = None,
    ) -> list[HybridHit]:
        if not self._documents or not query.strip():
            return []
        limit = top_k or settings.retrieval_top_k
        candidates = min(max(limit * 3, self._candidate_k), len(self._documents))

        sparse = self._bm25.search(query, top_k=candidates)
        keyword_scores = {doc_id: score for doc_id, score in sparse}

        dense_scores: dict[str, float] = {}
        dense_available = True
        try:
            doc_vectors = await self._ensure_vectors()
            query_vector = await self._embeddings.embed_query(query)
            for doc_id, vector in doc_vectors.items():
                score = cosine_similarity(query_vector, vector)
                if score > 0.0:
                    dense_scores[doc_id] = score
        except Exception:  # noqa: BLE001 - 远端 embedding 不可用时降级为纯关键词召回
            dense_available = False
            logger.warning("dense_embedding_failed_fallback_to_bm25", exc_info=True)
        dense_ranking = [
            doc_id
            for doc_id, _ in sorted(dense_scores.items(), key=lambda item: (-item[1], item[0]))[
                :candidates
            ]
        ]

        sparse_ranking = [doc_id for doc_id, _ in sparse]
        fused = rrf_fuse([sparse_ranking, dense_ranking], k=self._rrf_k)
        if not fused:
            return []

        hits: list[HybridHit] = []
        for doc_id, rrf_score in fused[: max(candidates, limit)]:
            vector_score = dense_scores.get(doc_id, 0.0)
            lexical_cov = term_coverage(query, self._texts[doc_id])
            rerank_score = self._w_keyword * lexical_cov + self._w_vector * max(0.0, vector_score)
            hits.append(
                HybridHit(
                    id=doc_id,
                    document=self._documents[doc_id],
                    score=rrf_score,
                    rerank_score=round(rerank_score, 6),
                    keyword_score=round(keyword_scores.get(doc_id, 0.0), 6),
                    vector_score=round(vector_score, 6),
                    meta={
                        "channels": {
                            "sparse": doc_id in keyword_scores,
                            "dense": dense_available and doc_id in dense_scores,
                        }
                    },
                )
            )
        # 先按 Rerank 分数，再按 RRF 原始分，最后按 id 保证稳定排序
        hits.sort(key=lambda hit: (-hit.rerank_score, -hit.score, hit.id))
        return hits[:limit]


__all__ = [
    "BM25Index",
    "HybridHit",
    "HybridRetriever",
    "rrf_fuse",
    "term_coverage",
    "tokenize",
]
