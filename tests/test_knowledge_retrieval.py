"""Milvus 向量存储扩展 + Milvus 知识检索 + 政策检索回退链路测试（全部用假客户端/假 store）。"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import pytest
from pydantic import SecretStr

from shopmind.core.config import settings
from shopmind.repositories import policies as policies_module
from shopmind.services.embeddings import hashing_embedding
from shopmind.services.knowledge_retrieval import (
    KnowledgeRetrievalUnavailable,
    MilvusKnowledgeRetriever,
)
from shopmind.services.retrieval import HybridHit, term_coverage
from shopmind.services.vector_store import MilvusVectorStore


class FakeSchema:
    def __init__(self) -> None:
        self.fields: list[dict[str, Any]] = []

    def add_field(self, name: str, dtype: Any, **kwargs: Any) -> None:
        self.fields.append({"name": name, "dtype": dtype, **kwargs})


class FakeIndexParams:
    def add_index(self, **kwargs: Any) -> None:
        self.index = kwargs


class FakeMilvusClient:
    def __init__(self) -> None:
        self.collections: dict[str, dict[str, Any]] = {}

    def has_collection(self, name: str) -> bool:
        return name in self.collections

    def create_schema(self, **_kwargs: Any) -> FakeSchema:
        return FakeSchema()

    def prepare_index_params(self) -> FakeIndexParams:
        return FakeIndexParams()

    def create_collection(self, collection_name: str, schema: FakeSchema, **_kwargs: Any) -> None:
        dim = next(field["dim"] for field in schema.fields if field["name"] == "vector")
        self.collections[collection_name] = {"dim": dim, "rows": {}, "schema": schema}

    def drop_collection(self, name: str) -> None:
        self.collections.pop(name, None)

    def describe_collection(self, name: str) -> dict[str, Any]:
        collection = self.collections[name]
        return {"fields": [{"name": "vector", "params": {"dim": collection["dim"]}}]}

    def load_collection(self, _name: str) -> None:
        return None

    def flush(self, _name: str) -> None:
        return None

    def upsert(self, name: str, records: list[dict[str, Any]]) -> dict[str, int]:
        rows = self.collections[name]["rows"]
        for record in records:
            rows[record["id"]] = dict(record)
        return {"upsert_count": len(records)}

    def delete(
        self,
        collection_name: str,
        *,
        ids: Sequence[str] | None = None,
        filter: str = "",
    ) -> dict[str, int]:
        rows = self.collections[collection_name]["rows"]
        if ids is not None:
            targets = [rid for rid in ids if rid in rows]
        else:
            doc_id = json.loads(filter.split("==", 1)[1].strip())
            targets = [rid for rid, row in rows.items() if row.get("doc_id") == doc_id]
        for rid in targets:
            rows.pop(rid, None)
        return {"delete_count": len(targets)}

    def query(
        self, collection_name: str, *, filter: str, output_fields: list[str], limit: int
    ) -> list[dict[str, Any]]:
        rows = list(self.collections[collection_name]["rows"].values())[:limit]
        return [{key: row.get(key) for key in output_fields} for row in rows]

    def search(
        self,
        *,
        collection_name: str,
        data: list[list[float]],
        limit: int,
        filter: str = "",
        output_fields: list[str] | None = None,
    ) -> list[list[dict[str, Any]]]:
        query_vector = data[0]
        scored = []
        for row in self.collections[collection_name]["rows"].values():
            score = sum(a * b for a, b in zip(query_vector, row["vector"], strict=True))
            scored.append((score, row))
        scored.sort(key=lambda item: (-item[0], item[1]["id"]))
        return [
            [
                {
                    "id": row["id"],
                    "distance": score,
                    "entity": {**row, "vector": None},
                }
                for score, row in scored[:limit]
            ]
        ]


def _row(chunk_id: str, doc_id: str, title: str, chapter: str, text: str) -> dict[str, Any]:
    full_text = f"{title}\n{chapter}\n{text}"
    return {
        "id": chunk_id,
        "vector": hashing_embedding(full_text, 64),
        "text": text,
        "doc_id": doc_id,
        "title": title,
        "chapter": chapter,
        "chunk_index": 0,
        "source": doc_id,
    }


# ---------------------------------------------------------------- vector store


def test_milvus_vector_store_ensures_collection_and_checks_dimension():
    client = FakeMilvusClient()
    store = MilvusVectorStore(client, "knowledge")
    store.ensure_collection(64)
    assert client.collections["knowledge"]["dim"] == 64
    # 同维度幂等：不重建、不丢已有数据
    store.upsert([_row("a1", "a.md", "标题", "章节", "退货运费由商家承担")])
    store.ensure_collection(64)
    assert list(client.collections["knowledge"]["rows"]) == ["a1"]
    # 维度不一致 → 明确要求 --recreate
    with pytest.raises(ValueError, match="维度"):
        store.ensure_collection(1024)
    assert client.collections["knowledge"]["dim"] == 64
    # recreate 重建为空集合
    store.ensure_collection(1024, recreate=True)
    assert client.collections["knowledge"]["dim"] == 1024
    assert client.collections["knowledge"]["rows"] == {}


def test_milvus_vector_store_upsert_search_fetch_and_delete_by_doc():
    client = FakeMilvusClient()
    store = MilvusVectorStore(client, "knowledge")
    store.ensure_collection(64)
    records = [
        _row(
            "a1", "a.md", "运费", "退货运费",
            "质量问题由商家承担退货运费，非质量问题由消费者承担。",
        ),
        _row("a2", "a.md", "运费", "配送时效", "直辖市及省会城市 24 小时内发货。"),
        _row("b1", "b.md", "退款", "退款时效", "售后审核通过后，退款会在 1-3 个工作日内原路退回。"),
    ]
    assert store.upsert(records) == 3

    hits = store.search(hashing_embedding("退货运费由谁承担", 64), top_k=2)
    assert [hit["id"] for hit in hits][0] == "a1"
    assert hits[0]["text"].startswith("质量问题由商家承担")
    assert hits[0]["metadata"]["doc_id"] == "a.md" and "vector" not in hits[0]["metadata"]

    rows = store.fetch_all()
    assert {row["id"] for row in rows} == {"a1", "a2", "b1"}
    assert all("vector" not in row for row in rows)

    # 更新 a.md：先按 doc_id 删旧再写新，b.md 不受影响
    assert store.delete_by_doc("a.md") == 2
    store.upsert([_row("a3", "a.md", "运费", "退货运费", "新版：质量问题由商家承担退货运费。")])
    assert {row["id"] for row in store.fetch_all()} == {"a3", "b1"}

    assert store.delete(["b1"]) == 1
    assert {row["id"] for row in store.fetch_all()} == {"a3"}

    missing = MilvusVectorStore(client, "not_created")
    assert missing.delete_by_doc("x.md") == 0


# ------------------------------------------------------------ milvus retriever


def _store_with_kb() -> MilvusVectorStore:
    client = FakeMilvusClient()
    store = MilvusVectorStore(client, "knowledge")
    store.ensure_collection(64)
    store.upsert(
        [
            _row(
                "k1", "03_运费与配送时效.md", "运费与配送时效", "退货运费承担",
                "质量问题由商家承担退货运费；非质量问题由消费者承担。",
            ),
            _row(
                "k2", "02_退款时效与到账.md", "退款时效与到账说明", "退款到账时效",
                "售后审核通过后，退款会在 1-3 个工作日内原路退回。",
            ),
            _row(
                "k3", "05_发票与价保.md", "发票与价格保护", "价格保护",
                "自签收之日起 7 天内发生降价可申请退差价。",
            ),
        ]
    )
    return store


def test_milvus_retriever_fuses_dense_sparse_and_reranks():
    store = _store_with_kb()
    from shopmind.services.embeddings import HashingEmbeddings

    retriever = MilvusKnowledgeRetriever(store, HashingEmbeddings(64), candidate_k=5)
    hits = asyncio.run(retriever.search("退货运费由谁承担", top_k=3))
    assert hits and hits[0].id == "k1"
    top = hits[0]
    assert top.retriever == "milvus:bm25+dense+rrf+rerank"
    assert top.score > 0 and top.keyword_score > 0 and top.vector_score > 0
    full_text = "运费与配送时效\n退货运费承担\n质量问题由商家承担退货运费；非质量问题由消费者承担。"
    expected_rerank = 0.6 * term_coverage("退货运费由谁承担", full_text) + 0.4 * top.vector_score
    assert top.rerank_score == pytest.approx(expected_rerank, abs=1e-4)
    assert top.rerank_score > 0
    assert top.meta["channels"] == {"sparse": True, "dense": True}
    assert top.document["doc_id"] == "03_运费与配送时效.md"
    assert top.document["chapter"] == "退货运费承担"
    assert top.document["source"] == "03_运费与配送时效.md"
    assert top.document["content"].startswith("质量问题由商家承担")
    assert len(hits) <= 3
    # 结果按重排分从高到低
    scores = [hit.rerank_score for hit in hits]
    assert scores == sorted(scores, reverse=True)

    refund_hits = asyncio.run(retriever.search("退款什么时候到账", top_k=2))
    assert refund_hits[0].id == "k2"
    assert asyncio.run(retriever.search("  ", top_k=3)) == []


def test_milvus_retriever_raises_unavailable_for_empty_kb_or_store_failure():
    class BrokenStore:
        def fetch_all(self) -> list[dict[str, Any]]:
            raise ConnectionError("milvus down")

    from shopmind.services.embeddings import HashingEmbeddings

    with pytest.raises(KnowledgeRetrievalUnavailable, match="Milvus 读取 chunk 失败"):
        asyncio.run(MilvusKnowledgeRetriever(BrokenStore(), HashingEmbeddings(64)).search("退货"))

    empty = MilvusVectorStore(FakeMilvusClient(), "knowledge")
    empty.ensure_collection(64)
    with pytest.raises(KnowledgeRetrievalUnavailable, match="知识库为空"):
        asyncio.run(MilvusKnowledgeRetriever(empty, HashingEmbeddings(64)).search("退货"))


# --------------------------------------------------- policies: milvus + fallback


def _fake_milvus_hit(
    chunk_id: str = "03_运费与配送时效.md#1-aaaa",
    content: str = "质量问题由商家承担退货运费；非质量问题由消费者承担。",
) -> HybridHit:
    return HybridHit(
        id=chunk_id,
        document={
            "id": chunk_id,
            "doc_id": "03_运费与配送时效.md",
            "title": "运费与配送时效",
            "content": content,
            "chapter": "退货运费承担",
            "source": "03_运费与配送时效.md",
            "tags": [],
        },
        score=0.032,
        rerank_score=0.72,
        keyword_score=1.25,
        vector_score=0.61,
        retriever="milvus:bm25+dense+rrf+rerank",
        meta={"source": "milvus", "channels": {"sparse": True, "dense": True}},
    )


def test_policies_uses_milvus_retriever_when_enabled(monkeypatch):
    monkeypatch.setattr(settings, "milvus_uri", "http://127.0.0.1:19530")

    class FakeKnowledgeRetriever:
        def __init__(self) -> None:
            self.queries: list[str] = []

        async def search(self, query: str, *, top_k: int | None = None) -> list[HybridHit]:
            self.queries.append(query)
            return [_fake_milvus_hit()]

    fake = FakeKnowledgeRetriever()
    monkeypatch.setattr(policies_module, "get_knowledge_retriever", lambda: fake)
    hits = asyncio.run(policies_module.search_policies_hybrid("退货运费由谁承担"))
    assert fake.queries == ["退货运费由谁承担"]
    assert len(hits) == 1
    top = hits[0]
    assert top["id"] == "03_运费与配送时效.md#1-aaaa"
    assert top["content"].startswith("质量问题由商家承担")
    retrieval = top["retrieval"]
    assert retrieval["retriever"] == "milvus:bm25+dense+rrf+rerank"
    assert retrieval["doc_id"] == "03_运费与配送时效.md"
    assert retrieval["chapter"] == "退货运费承担"
    assert retrieval["channels"] == {"sparse": True, "dense": True}
    assert retrieval["rerank_score"] == 0.72


def test_policies_falls_back_to_in_memory_retrieval_when_milvus_unavailable(monkeypatch, caplog):
    monkeypatch.setattr(settings, "milvus_uri", "http://127.0.0.1:19530")
    reset_calls: list[bool] = []

    def broken() -> Any:
        raise RuntimeError("Milvus 未配置或连接失败")

    monkeypatch.setattr(policies_module, "get_knowledge_retriever", broken)
    monkeypatch.setattr(
        policies_module, "reset_knowledge_retriever", lambda: reset_calls.append(True)
    )
    with caplog.at_level("WARNING"):
        hits = asyncio.run(policies_module.search_policies_hybrid("化妆品拆封了过敏还能退货吗"))
    assert hits and hits[0]["id"] == "POL-002"
    assert hits[0]["retrieval"]["retriever"] == "hybrid:bm25+dense+rrf+rerank"
    assert reset_calls == [True]
    assert any("fallback_to_memory" in record.getMessage() for record in caplog.records)


def test_policies_falls_back_when_knowledge_base_is_empty(monkeypatch):
    monkeypatch.setattr(settings, "milvus_uri", "http://127.0.0.1:19530")

    class EmptyKnowledgeRetriever:
        async def search(self, query: str, *, top_k: int | None = None) -> list[HybridHit]:
            raise KnowledgeRetrievalUnavailable("知识库为空：请先运行 ingest_knowledge 入库")

    monkeypatch.setattr(
        policies_module, "get_knowledge_retriever", lambda: EmptyKnowledgeRetriever()
    )
    hits = asyncio.run(policies_module.search_policies_hybrid("退款几个工作日到账"))
    assert hits and hits[0]["id"] == "POL-004"


def test_policies_skips_milvus_entirely_when_rag_disabled(monkeypatch):
    monkeypatch.setattr(settings, "milvus_uri", "http://127.0.0.1:19530")
    monkeypatch.setattr(settings, "rag_milvus_enabled", False)

    def must_not_be_called() -> Any:
        raise AssertionError("RAG_MILVUS_ENABLED=false 时不应触碰 Milvus")

    monkeypatch.setattr(policies_module, "get_knowledge_retriever", must_not_be_called)
    hits = asyncio.run(policies_module.search_policies_hybrid("七天无理由退货的条件是什么"))
    assert hits and hits[0]["id"] == "POL-001"


def test_knowledge_retriever_requires_dashscope_key_config(monkeypatch):
    """get_knowledge_retriever 在 Milvus 未启用时给出明确错误（由上层回退）。"""
    monkeypatch.setattr(settings, "milvus_uri", None)
    policies_module.reset_knowledge_retriever()
    monkeypatch.setattr(settings, "dashscope_api_key", SecretStr("test-key"))
    with pytest.raises(RuntimeError, match="Milvus"):
        policies_module.get_knowledge_retriever()
