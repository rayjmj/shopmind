"""售后政策检索：优先 Milvus 知识库（稠密 + BM25 → RRF → 重排），不可用时回退进程内混合检索。

- Milvus 链路：`services/knowledge_retrieval.MilvusKnowledgeRetriever` 读取
  ingest_knowledge 写入的 chunk（docs/knowledge/*.md → text-embedding-v4 → Milvus）；
- 回退链路：进程内 HybridRetriever（DEMO_POLICIES 4 条，离线哈希向量 + BM25），
  保证 Milvus 未启动 / 集合为空 / 维度不匹配时检索接口仍然可用；
- 每条结果附带 `retrieval` 字段（RRF 分、关键词分、向量分、重排分、命中通道、retriever），
  便于在 tool_trace / 评测里核对「为什么是这条」。
"""

from __future__ import annotations

import logging
from typing import Any

from shopmind.core.config import settings
from shopmind.core.milvus import create_milvus_client
from shopmind.data.demo import DEMO_POLICIES
from shopmind.services.embeddings import get_embedding_provider
from shopmind.services.knowledge_retrieval import MilvusKnowledgeRetriever
from shopmind.services.retrieval import HybridHit, HybridRetriever
from shopmind.services.vector_store import MilvusVectorStore

logger = logging.getLogger(__name__)

_retriever: HybridRetriever | None = None
_knowledge_retriever: MilvusKnowledgeRetriever | None = None
_knowledge_client: Any = None


def get_policy_retriever() -> HybridRetriever:
    global _retriever
    if _retriever is None:
        _retriever = HybridRetriever(DEMO_POLICIES, text_fields=("title", "content", "tags"))
    return _retriever


def reset_policy_retriever() -> None:
    global _retriever
    _retriever = None


def get_knowledge_retriever() -> MilvusKnowledgeRetriever:
    """惰性构建 Milvus 知识检索器（复用同一个 pymilvus 客户端）。"""
    global _knowledge_retriever, _knowledge_client
    if _knowledge_retriever is None:
        client = create_milvus_client()
        if client is None:
            raise RuntimeError("Milvus 未配置或连接失败")
        _knowledge_client = client
        store = MilvusVectorStore(client, settings.milvus_collection)
        _knowledge_retriever = MilvusKnowledgeRetriever(store, get_embedding_provider())
    return _knowledge_retriever


def reset_knowledge_retriever() -> None:
    global _knowledge_retriever, _knowledge_client
    if _knowledge_client is not None:
        try:
            _knowledge_client.close()
        except Exception:  # noqa: BLE001 - 关闭失败不影响重置
            logger.debug("close_milvus_knowledge_client_failed", exc_info=True)
    _knowledge_retriever = None
    _knowledge_client = None


def _hit_to_policy(hit: HybridHit) -> dict[str, Any]:
    doc = dict(hit.document)
    doc["retrieval"] = {
        "id": hit.id,
        "doc_id": hit.document.get("doc_id", ""),
        "chapter": hit.document.get("chapter", ""),
        "score": round(hit.score, 6),
        "rerank_score": hit.rerank_score,
        "keyword_score": hit.keyword_score,
        "vector_score": hit.vector_score,
        "retriever": (
            "hybrid:bm25+dense+rrf+rerank"
            if hit.retriever == "hybrid"
            else hit.retriever
        ),
        "channels": hit.meta.get("channels", {}),
    }
    return doc


async def _search_milvus(query: str, limit: int) -> list[dict[str, Any]] | None:
    if not (settings.rag_milvus_enabled and settings.milvus_enabled):
        return None
    try:
        hits = await get_knowledge_retriever().search(query, top_k=limit)
    except Exception as exc:  # noqa: BLE001 - 任何失败都回退到进程内检索
        logger.warning("milvus_knowledge_retrieval_failed_fallback_to_memory: %s", exc)
        reset_knowledge_retriever()
        return None
    if not hits:
        return None
    return [_hit_to_policy(hit) for hit in hits]


async def search_policies_hybrid(query: str, *, top_k: int | None = None) -> list[dict[str, Any]]:
    limit = top_k or settings.retrieval_top_k
    milvus_results = await _search_milvus(query, limit)
    if milvus_results is not None:
        return milvus_results
    hits = await get_policy_retriever().search(query, top_k=limit)
    return [_hit_to_policy(hit) for hit in hits]


def search_policies(query: str, *, top_k: int = 2) -> list[dict[str, Any]]:
    """旧版同步关键词打分，仅作降级与兼容保留。"""
    scored: list[tuple[int, dict[str, Any]]] = []
    for policy in DEMO_POLICIES:
        score = sum(1 for tag in policy["tags"] if tag in query)
        if score:
            scored.append((score, dict(policy)))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [policy for _, policy in scored[:top_k]]
