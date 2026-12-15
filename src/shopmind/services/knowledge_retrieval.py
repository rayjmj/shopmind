"""Milvus 知识库混合检索：Milvus 稠密召回 + BM25 稀疏召回 → RRF → 轻量 Rerank。

- 稠密通道：Embedding(查询) → MilvusVectorStore.search（COSINE）；
- 稀疏通道：从 Milvus 读取全部 chunk（语料即索引，不存在第二份“内存知识库”），
  用 BM25Index 计算稀疏分数；
- 两路用 rrf_fuse(k=60) 融合，再按「词项覆盖率 × 0.6 + 余弦 × 0.4」重排；
- 任一环节失败（Milvus 不可用、集合为空/维度不匹配、Embedding 失败）抛
  KnowledgeRetrievalUnavailable，由 repositories/policies.py 回退到进程内
  HybridRetriever（演示政策兜底），保证检索接口永远有响应。
"""

from __future__ import annotations

import logging
from typing import Any

from shopmind.core.config import settings
from shopmind.services.embeddings import EmbeddingProvider, get_embedding_provider
from shopmind.services.retrieval import BM25Index, HybridHit, rrf_fuse, term_coverage

logger = logging.getLogger(__name__)


class KnowledgeRetrievalUnavailable(RuntimeError):
    """Milvus 知识检索不可用或知识库为空，调用方应回退到进程内检索。"""


class MilvusKnowledgeRetriever:
    retriever_name = "milvus:bm25+dense+rrf+rerank"

    def __init__(
        self,
        store: Any,
        embeddings: EmbeddingProvider | None = None,
        *,
        candidate_k: int = 8,
        rrf_k: int = 60,
        rerank_weight_keyword: float = 0.6,
        rerank_weight_vector: float = 0.4,
    ) -> None:
        self._store = store
        self._embeddings = embeddings or get_embedding_provider()
        self._candidate_k = candidate_k
        self._rrf_k = rrf_k
        self._w_keyword = rerank_weight_keyword
        self._w_vector = rerank_weight_vector

    @staticmethod
    def _row_text(row: dict[str, Any]) -> str:
        chapter = str(row.get("chapter") or "")
        parts = [str(row.get("title") or "")]
        if chapter and chapter != "正文":
            parts.append(chapter)
        parts.append(str(row.get("text") or ""))
        return "\n".join(part for part in parts if part)

    async def search(self, query: str, *, top_k: int | None = None) -> list[HybridHit]:
        if not query.strip():
            return []
        limit = top_k or settings.retrieval_top_k
        try:
            rows = self._store.fetch_all()
        except Exception as exc:  # noqa: BLE001 - Milvus 不可用统一降级
            raise KnowledgeRetrievalUnavailable(f"Milvus 读取 chunk 失败：{exc}") from exc
        rows_by_id = {str(row["id"]): row for row in rows if row.get("id") is not None}
        if not rows_by_id:
            raise KnowledgeRetrievalUnavailable("知识库为空：请先运行 ingest_knowledge 入库")

        candidate_k = min(max(limit * 3, self._candidate_k), len(rows_by_id))
        texts = {chunk_id: self._row_text(row) for chunk_id, row in rows_by_id.items()}

        # 稀疏通道（BM25，语料来自 Milvus 中的 chunk）
        sparse = BM25Index(texts).search(query, top_k=candidate_k)
        sparse_scores = {chunk_id: score for chunk_id, score in sparse}

        # 稠密通道（查询向量 → Milvus）
        try:
            query_vector = await self._embeddings.embed_query(query)
            dense_raw = self._store.search(query_vector, top_k=candidate_k)
        except Exception as exc:  # noqa: BLE001 - Embedding/Milvus 失败统一降级
            raise KnowledgeRetrievalUnavailable(f"Milvus 稠密检索失败：{exc}") from exc
        dense_scores: dict[str, float] = {}
        for hit in dense_raw:
            chunk_id = str(hit.get("id"))
            if chunk_id in rows_by_id:
                dense_scores[chunk_id] = max(0.0, float(hit.get("score") or 0.0))
        dense_ranking = [
            chunk_id
            for chunk_id, _ in sorted(
                dense_scores.items(), key=lambda item: (-item[1], item[0])
            )[:candidate_k]
        ]

        fused = rrf_fuse(
            [[chunk_id for chunk_id, _ in sparse], dense_ranking], k=self._rrf_k
        )
        if not fused:
            return []

        hits: list[HybridHit] = []
        for chunk_id, rrf_score in fused[: max(candidate_k, limit)]:
            row = rows_by_id[chunk_id]
            vector_score = dense_scores.get(chunk_id, 0.0)
            lexical_cov = term_coverage(query, texts[chunk_id])
            rerank_score = self._w_keyword * lexical_cov + self._w_vector * vector_score
            document = {
                "id": chunk_id,
                "doc_id": str(row.get("doc_id") or ""),
                "title": str(row.get("title") or ""),
                "content": str(row.get("text") or ""),
                "chapter": str(row.get("chapter") or "正文"),
                "source": str(row.get("source") or ""),
                "tags": [],
            }
            hits.append(
                HybridHit(
                    id=chunk_id,
                    document=document,
                    score=rrf_score,
                    rerank_score=round(rerank_score, 6),
                    keyword_score=round(sparse_scores.get(chunk_id, 0.0), 6),
                    vector_score=round(vector_score, 6),
                    retriever=self.retriever_name,
                    meta={
                        "source": "milvus",
                        "channels": {
                            "sparse": chunk_id in sparse_scores,
                            "dense": chunk_id in dense_scores,
                        },
                    },
                )
            )
        hits.sort(key=lambda hit: (-hit.rerank_score, -hit.score, hit.id))
        return hits[:limit]


__all__ = ["KnowledgeRetrievalUnavailable", "MilvusKnowledgeRetriever"]
