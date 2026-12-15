"""Milvus 向量读写封装。

只处理「向量 + 文本 + metadata」，不绑定具体 Embedding 实现；
RAG 入库（scripts/ingest_knowledge.py）与检索（services/knowledge_retrieval.py）都通过这里读写。
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from typing import Any

from pymilvus import DataType, MilvusClient

logger = logging.getLogger(__name__)

# 知识 chunk 的标量字段（集合开启动态字段，这些字段显式声明便于过滤与查看）
CHUNK_FIELDS: tuple[str, ...] = (
    "id",
    "vector",
    "text",
    "doc_id",
    "title",
    "chapter",
    "chunk_index",
    "source",
)


def _quote(value: str) -> str:
    """Milvus 过滤表达式里的字符串字面量（JSON 双引号转义）。"""
    return json.dumps(value, ensure_ascii=False)


class MilvusVectorStore:
    def __init__(self, client: MilvusClient, collection: str) -> None:
        self._client = client
        self._collection = collection

    @property
    def collection(self) -> str:
        return self._collection

    def ensure_collection(self, dimension: int, *, recreate: bool = False) -> None:
        """幂等建表：主键 id + 向量 vector + 原文 text + chunk 元数据字段。"""
        if self._client.has_collection(self._collection):
            if recreate:
                self._client.drop_collection(self._collection)
            else:
                existing = self.collection_dimension()
                if existing is not None and int(existing) != int(dimension):
                    raise ValueError(
                        f"集合 {self._collection} 已存在但维度为 {existing}，当前 Embedding 维度为 "
                        f"{dimension}；请使用 ingest_knowledge --full --recreate 重建集合"
                    )
                return

        schema = self._client.create_schema(
            auto_id=False, enable_dynamic_field=True
        )
        schema.add_field("id", DataType.VARCHAR, is_primary=True, max_length=128)
        schema.add_field("vector", DataType.FLOAT_VECTOR, dim=dimension)
        schema.add_field("text", DataType.VARCHAR, max_length=65535)
        schema.add_field("doc_id", DataType.VARCHAR, max_length=512)
        schema.add_field("title", DataType.VARCHAR, max_length=512)
        schema.add_field("chapter", DataType.VARCHAR, max_length=1024)
        schema.add_field("chunk_index", DataType.INT64)
        schema.add_field("source", DataType.VARCHAR, max_length=1024)

        index_params = self._client.prepare_index_params()
        index_params.add_index(
            field_name="vector", index_type="AUTOINDEX", metric_type="COSINE"
        )
        self._client.create_collection(
            collection_name=self._collection,
            schema=schema,
            index_params=index_params,
        )

    def collection_dimension(self) -> int | None:
        """读取已有集合的向量维度；客户端不支持 describe 时返回 None。"""
        try:
            description = self._client.describe_collection(self._collection)
            for field in description.get("fields", []):
                if field.get("name") == "vector":
                    params = field.get("params") or {}
                    dim = params.get("dim")
                    return int(dim) if dim is not None else None
        except Exception:  # noqa: BLE001 - 某些客户端/假实现不支持 describe
            return None
        return None

    def upsert(self, records: Sequence[dict[str, Any]]) -> int:
        if not records:
            return 0
        self._client.load_collection(self._collection)
        result = self._client.upsert(self._collection, list(records))
        # 确保写入对后续 search 立即可见
        self._client.flush(self._collection)
        return int(result.get("upsert_count", len(records)))

    def search(
        self,
        vector: Sequence[float],
        *,
        top_k: int = 5,
        filter_expr: str = "",
    ) -> list[dict[str, Any]]:
        self._client.load_collection(self._collection)
        results = self._client.search(
            collection_name=self._collection,
            data=[list(vector)],
            limit=top_k,
            filter=filter_expr,
            output_fields=["*"],
        )
        hits = results[0] if results else []
        return [
            {
                "id": hit["id"],
                "score": float(hit["distance"]),
                "text": hit.get("entity", {}).get("text"),
                "metadata": {
                    key: value
                    for key, value in hit.get("entity", {}).items()
                    if key not in {"id", "text", "vector"}
                },
            }
            for hit in hits
        ]

    def fetch_all(
        self,
        *,
        output_fields: Sequence[str] = (
            "id",
            "text",
            "doc_id",
            "title",
            "chapter",
            "chunk_index",
            "source",
        ),
        limit: int = 16384,
    ) -> list[dict[str, Any]]:
        """取出集合内全部 chunk（BM25 稀疏通道语料 + 证据回溯用）；空集合返回 []。"""
        self._client.load_collection(self._collection)
        rows = self._client.query(
            collection_name=self._collection,
            filter="",
            output_fields=list(output_fields),
            limit=limit,
        )
        return [dict(row) for row in rows]

    def delete(self, ids: Sequence[str]) -> int:
        result = self._client.delete(self._collection, ids=list(ids))
        self._client.flush(self._collection)
        return int(result.get("delete_count", 0))

    def delete_by_doc(self, doc_id: str) -> int:
        """删除某篇文档的所有旧 chunk（文档更新/删除时先清旧再写新）。"""
        if not self._client.has_collection(self._collection):
            return 0
        self._client.load_collection(self._collection)
        result = self._client.delete(
            collection_name=self._collection,
            filter=f"doc_id == {_quote(doc_id)}",
        )
        self._client.flush(self._collection)
        return int(result.get("delete_count", 0))


__all__ = ["CHUNK_FIELDS", "MilvusVectorStore"]
