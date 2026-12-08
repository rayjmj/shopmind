"""Milvus 向量读写封装。

只处理「向量 + 文本 + metadata」，不绑定具体 Embedding 实现；
以后接入 RAG 时，由调用方先生成向量，再交给这里存取。
"""

from collections.abc import Sequence
from typing import Any

from pymilvus import DataType, MilvusClient


class MilvusVectorStore:
    def __init__(self, client: MilvusClient, collection: str) -> None:
        self._client = client
        self._collection = collection

    def ensure_collection(self, dimension: int) -> None:
        """幂等建表：主键 id + 向量 vector + 原文 text，其余字段走动态字段。"""
        if self._client.has_collection(self._collection):
            return

        schema = self._client.create_schema(
            auto_id=False, enable_dynamic_field=True
        )
        schema.add_field("id", DataType.VARCHAR, is_primary=True, max_length=64)
        schema.add_field("vector", DataType.FLOAT_VECTOR, dim=dimension)
        schema.add_field("text", DataType.VARCHAR, max_length=65535)

        index_params = self._client.prepare_index_params()
        index_params.add_index(
            field_name="vector", index_type="AUTOINDEX", metric_type="COSINE"
        )
        self._client.create_collection(
            collection_name=self._collection,
            schema=schema,
            index_params=index_params,
        )

    def upsert(self, records: Sequence[dict[str, Any]]) -> int:
        self._client.load_collection(self._collection)
        result = self._client.upsert(self._collection, list(records))
        # 确保写入对后续 search 立即可见
        self._client.flush(self._collection)
        return int(result["upsert_count"])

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

    def delete(self, ids: Sequence[str]) -> int:
        result = self._client.delete(self._collection, ids=list(ids))
        self._client.flush(self._collection)
        return int(result["delete_count"])
