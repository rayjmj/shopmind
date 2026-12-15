"""售后政策检索：BM25 稀疏召回 + Embedding 稠密召回 → RRF 融合 → 轻量 Rerank。

- 对外同时保留同步 `search_policies`（旧关键词打分，向后兼容）与异步
  `search_policies_hybrid`（新链路：BM25 + 向量 + RRF + 重排）；
- 每条结果附带 `retrieval` 字段（RRF 分、关键词分、向量分、重排分、命中通道），
  便于在 tool_trace / 评测里核对「为什么是这条」。
"""

from __future__ import annotations

from typing import Any

from shopmind.core.config import settings
from shopmind.data.demo import DEMO_POLICIES
from shopmind.services.retrieval import HybridRetriever

_retriever: HybridRetriever | None = None


def get_policy_retriever() -> HybridRetriever:
    global _retriever
    if _retriever is None:
        _retriever = HybridRetriever(DEMO_POLICIES, text_fields=("title", "content", "tags"))
    return _retriever


def reset_policy_retriever() -> None:
    global _retriever
    _retriever = None


async def search_policies_hybrid(query: str, *, top_k: int | None = None) -> list[dict[str, Any]]:
    hits = await get_policy_retriever().search(query, top_k=top_k or settings.retrieval_top_k)
    results: list[dict[str, Any]] = []
    for hit in hits:
        doc = dict(hit.document)
        doc["retrieval"] = {
            "id": hit.id,
            "score": round(hit.score, 6),
            "rerank_score": hit.rerank_score,
            "keyword_score": hit.keyword_score,
            "vector_score": hit.vector_score,
            "retriever": "hybrid:bm25+dense+rrf+rerank",
            "channels": hit.meta.get("channels", {}),
        }
        results.append(doc)
    return results


def search_policies(query: str, *, top_k: int = 2) -> list[dict[str, Any]]:
    """旧版同步关键词打分，仅作降级与兼容保留。"""
    scored: list[tuple[int, dict[str, Any]]] = []
    for policy in DEMO_POLICIES:
        score = sum(1 for tag in policy["tags"] if tag in query)
        if score:
            scored.append((score, dict(policy)))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [policy for _, policy in scored[:top_k]]
