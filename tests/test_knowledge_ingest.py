"""RAG 知识入库幂等 / 增量测试（Fake Embedding / Fake VectorStore / Fake 清单，不依赖外部服务）。"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from shopmind.repositories.knowledge import KnowledgeDocument
from shopmind.services.embeddings import hashing_embedding
from shopmind.services.knowledge import KnowledgeIngestor


class FakeEmbeddings:
    name = "fake-embed"
    model = "fake-v1"

    def __init__(self, dimension: int = 32, model: str = "fake-v1") -> None:
        self._dim = dimension
        self.model = model
        self.embedded_batches: list[list[str]] = []
        self.query_calls = 0

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.embedded_batches.append(list(texts))
        return [hashing_embedding(text, self._dim) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        self.query_calls += 1
        return hashing_embedding(text, self._dim)


class InMemoryVectorStore:
    """模拟 Milvus：按 id 存行，支持按 doc_id 过滤删除、余弦检索。"""

    def __init__(self) -> None:
        self.dimension: int | None = None
        self.rows: dict[str, dict[str, Any]] = {}
        self.ensure_calls: list[tuple[int, bool]] = []
        self.deleted_doc_ids: list[str] = []

    def ensure_collection(self, dimension: int, *, recreate: bool = False) -> None:
        self.ensure_calls.append((dimension, recreate))
        if self.dimension is not None and self.dimension != dimension and not recreate:
            raise ValueError(f"维度不匹配：已有 {self.dimension}，新 {dimension}")
        if recreate or self.dimension is None:
            self.dimension = dimension
            self.rows.clear()

    def upsert(self, records: Sequence[dict[str, Any]]) -> int:
        for record in records:
            assert len(record["vector"]) == self.dimension
            self.rows[record["id"]] = dict(record)
        return len(records)

    def delete_by_doc(self, doc_id: str) -> int:
        self.deleted_doc_ids.append(doc_id)
        ids = [rid for rid, row in self.rows.items() if row["doc_id"] == doc_id]
        for rid in ids:
            del self.rows[rid]
        return len(ids)

    def fetch_all(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self.rows.values()]

    def search(self, vector: Sequence[float], *, top_k: int = 5) -> list[dict[str, Any]]:
        scored = []
        for row in self.rows.values():
            score = sum(a * b for a, b in zip(vector, row["vector"], strict=True))
            scored.append((score, row))
        scored.sort(key=lambda item: (-item[0], item[1]["id"]))
        return [
            {
                "id": row["id"],
                "score": max(0.0, score),
                "text": row["text"],
                "metadata": {k: v for k, v in row.items() if k not in {"id", "text", "vector"}},
            }
            for score, row in scored[:top_k]
        ]


class InMemoryDocStore:
    def __init__(self) -> None:
        self.docs: dict[str, KnowledgeDocument] = {}
        self.save_calls: list[str] = []

    async def get(self, doc_id: str) -> KnowledgeDocument | None:
        return self.docs.get(doc_id)

    async def list_all(self) -> list[KnowledgeDocument]:
        return [self.docs[key] for key in sorted(self.docs)]

    async def save(self, document: KnowledgeDocument) -> None:
        self.save_calls.append(document.doc_id)
        self.docs[document.doc_id] = document


DOC_A = """# 退换货规则

## 七天无理由

签收后 7 天内，商品完好可申请无理由退货。定制商品、拆封化妆品除外。

## 质量问题

自签收起 15 天内可申请退货或换货，质量问题不受七天限制。
"""

DOC_B = """# 配送说明

## 配送时效

直辖市及省会城市 24 小时内发货，物流时效 1-3 天。其他城市 48 小时内发货。
"""


@pytest.fixture
def env(tmp_path: Path):
    docs_dir = tmp_path / "knowledge"
    (docs_dir / "faq").mkdir(parents=True)
    (docs_dir / "退货.md").write_text(DOC_A, encoding="utf-8")
    (docs_dir / "faq" / "配送.md").write_text(DOC_B, encoding="utf-8")

    embeddings = FakeEmbeddings()
    store = InMemoryVectorStore()
    repository = InMemoryDocStore()
    ingestor = KnowledgeIngestor(
        embeddings=embeddings,
        vector_store=store,
        repository=repository,
        docs_dir=docs_dir,
        max_chars=60,
        overlap_chars=10,
    )
    return ingestor, embeddings, store, repository, docs_dir


def test_first_incremental_run_ingests_all_docs_with_metadata(env):
    ingestor, embeddings, store, repository, _docs_dir = env
    report = asyncio.run(ingestor.run())
    assert report.mode == "incremental"
    assert (report.scanned, report.updated, report.unchanged, report.deleted) == (2, 2, 0, 0)
    assert report.embed_calls == 2
    assert report.chunks_upserted == len(store.rows) > 2

    assert set(repository.docs) == {"退货.md", "faq/配送.md"}
    doc = repository.docs["退货.md"]
    assert doc.status == "active" and doc.title == "退换货规则"
    assert doc.content_hash and len(doc.content_hash) == 64
    assert doc.config_hash == ingestor.config_hash
    assert doc.embedding_provider == "fake-embed" and doc.embedding_model == "fake-v1"
    assert doc.embedding_dim == 32 and doc.chunk_count > 0
    assert doc.char_count > 0
    assert doc.ingested_at is not None

    assert {row["doc_id"] for row in store.rows.values()} == {"退货.md", "faq/配送.md"}
    for row in store.rows.values():
        assert len(row["vector"]) == 32
        assert row["title"] and row["source"] == row["doc_id"]

    chapters = {row["chapter"] for row in store.rows.values() if row["doc_id"] == "退货.md"}
    assert "七天无理由" in chapters and "质量问题" in chapters


def test_second_run_without_changes_skips_everything_without_embedding_calls(env):
    ingestor, embeddings, store, repository, _docs_dir = env
    asyncio.run(ingestor.run())
    first_rows = dict(store.rows)
    calls_before = len(embeddings.embedded_batches)
    saves_before = len(repository.save_calls)

    report = asyncio.run(ingestor.run())
    assert (report.scanned, report.updated, report.unchanged, report.deleted) == (2, 0, 2, 0)
    assert report.embed_calls == 0 and report.chunks_upserted == 0 and report.chunks_deleted == 0
    assert len(embeddings.embedded_batches) == calls_before  # 未调用 Embedding
    assert len(repository.save_calls) == saves_before  # 清单也无需重写
    assert store.rows.keys() == first_rows.keys()
    assert {k: v["text"] for k, v in store.rows.items()} == {
        k: v["text"] for k, v in first_rows.items()
    }


def test_modifying_one_doc_reembeds_only_that_doc_and_replaces_its_chunks(env):
    ingestor, embeddings, store, repository, docs_dir = env
    asyncio.run(ingestor.run())
    old_doc_chunks = {rid for rid, row in store.rows.items() if row["doc_id"] == "退货.md"}
    other_chunks = {rid for rid, row in store.rows.items() if row["doc_id"] == "faq/配送.md"}
    calls_before = len(embeddings.embedded_batches)
    old_hash = repository.docs["退货.md"].content_hash

    (docs_dir / "退货.md").write_text(
        DOC_A.replace("15 天", "30 天")
        + "\n## 运费\n\n质量问题由商家承担退货运费，非质量问题由消费者承担。\n",
        encoding="utf-8",
    )
    report = asyncio.run(ingestor.run())

    assert (report.updated, report.unchanged, report.deleted) == (1, 1, 0)
    assert report.updated_docs == ["退货.md"] and report.unchanged_docs == ["faq/配送.md"]
    assert report.embed_calls == 1 and len(embeddings.embedded_batches) == calls_before + 1
    assert repository.docs["退货.md"].content_hash != old_hash
    new_doc_chunks = {rid for rid, row in store.rows.items() if row["doc_id"] == "退货.md"}
    # 未变的前置块 id 可复用，内容变了的块 id 变化
    assert new_doc_chunks and new_doc_chunks != old_doc_chunks
    assert new_doc_chunks - old_doc_chunks  # 至少新 chunk 出现
    assert repository.docs["退货.md"].chunk_count == len(new_doc_chunks)
    assert report.chunks_deleted == len(old_doc_chunks)
    other_chunks_after = {
        rid for rid, row in store.rows.items() if row["doc_id"] == "faq/配送.md"
    }
    assert other_chunks_after == other_chunks
    new_texts = "\n".join(
        row["text"] for row in store.rows.values() if row["doc_id"] == "退货.md"
    )
    assert "30 天" in new_texts and "15 天" not in new_texts and "退货运费" in new_texts


def test_deleting_a_doc_prunes_its_vectors_and_marks_manifest_deleted(env):
    ingestor, embeddings, store, repository, docs_dir = env
    asyncio.run(ingestor.run())
    b_chunks_before = repository.docs["faq/配送.md"].chunk_count

    (docs_dir / "faq" / "配送.md").unlink()
    report = asyncio.run(ingestor.run())
    assert (report.scanned, report.updated, report.unchanged, report.deleted) == (1, 0, 1, 1)
    assert report.deleted_docs == ["faq/配送.md"]
    assert report.chunks_deleted == b_chunks_before
    assert all(row["doc_id"] != "faq/配送.md" for row in store.rows.values())
    recorded = repository.docs["faq/配送.md"]
    assert recorded.status == "deleted" and recorded.chunk_count == 0
    assert repository.docs["退货.md"].status == "active"
    assert report.embed_calls == 0


def test_readding_a_previously_deleted_doc_reingests_it(env):
    ingestor, embeddings, store, repository, docs_dir = env
    asyncio.run(ingestor.run())
    (docs_dir / "faq" / "配送.md").unlink()
    asyncio.run(ingestor.run())
    assert repository.docs["faq/配送.md"].status == "deleted"
    rows_after_delete = len(store.rows)

    (docs_dir / "faq" / "配送.md").write_text(DOC_B, encoding="utf-8")
    report = asyncio.run(ingestor.run())
    assert report.updated == 1 and report.updated_docs == ["faq/配送.md"]
    assert repository.docs["faq/配送.md"].status == "active"
    assert repository.docs["faq/配送.md"].chunk_count > 0
    assert len(store.rows) > rows_after_delete
    assert any(row["doc_id"] == "faq/配送.md" for row in store.rows.values())


def test_full_mode_reembeds_unchanged_docs_and_recreate_rebuilds_collection(env):
    ingestor, embeddings, store, repository, _docs_dir = env
    asyncio.run(ingestor.run())
    calls_before = len(embeddings.embedded_batches)

    report = asyncio.run(ingestor.run("full"))
    assert (report.scanned, report.updated, report.unchanged) == (2, 2, 0)
    assert len(embeddings.embedded_batches) == calls_before + 2  # 全量：所有文档重新 Embedding
    assert report.chunks_upserted == len(store.rows)

    report2 = asyncio.run(ingestor.run("full", recreate=True))
    assert report2.updated == 2
    assert store.ensure_calls[-1] == (32, True)
    assert store.dimension == 32 and len(store.rows) > 0
    # 再次增量：重建后清单 fingerprint 仍一致 → 全部跳过
    report3 = asyncio.run(ingestor.run("incremental"))
    assert report3.unchanged == 2 and report3.updated == 0


def test_changing_split_config_or_embedding_model_changes_config_hash_and_reingests(tmp_path: Path):
    docs_dir = tmp_path / "kb"
    docs_dir.mkdir()
    (docs_dir / "a.md").write_text(DOC_A, encoding="utf-8")
    embeddings = FakeEmbeddings(dimension=32)
    store = InMemoryVectorStore()
    repository = InMemoryDocStore()
    first = KnowledgeIngestor(
        embeddings=embeddings, vector_store=store, repository=repository,
        docs_dir=docs_dir, max_chars=60, overlap_chars=10,
    )
    asyncio.run(first.run())
    old_cfg = repository.docs["a.md"].config_hash

    # 切分参数变化 → 配置指纹变化 → 即使内容哈希没变也要重算
    shifted = KnowledgeIngestor(
        embeddings=embeddings, vector_store=store, repository=repository,
        docs_dir=docs_dir, max_chars=80, overlap_chars=10,
    )
    assert shifted.config_hash != old_cfg
    report = asyncio.run(shifted.run())
    assert report.updated == 1 and report.unchanged == 0 and report.embed_calls == 1
    assert repository.docs["a.md"].config_hash == shifted.config_hash

    other = KnowledgeIngestor(
        embeddings=FakeEmbeddings(dimension=32, model="fake-v2"),
        vector_store=store,
        repository=repository,
        docs_dir=docs_dir, max_chars=80, overlap_chars=10,
    )
    report2 = asyncio.run(other.run())
    assert report2.updated == 1
    assert repository.docs["a.md"].embedding_model == "fake-v2"

    # 换维度（64）而不重建 → 明确报错；--recreate 才允许
    dim64 = KnowledgeIngestor(
        embeddings=FakeEmbeddings(dimension=64), vector_store=store, repository=repository,
        docs_dir=docs_dir, max_chars=80, overlap_chars=10,
    )
    with pytest.raises(ValueError, match="维度"):
        asyncio.run(dim64.run())
    report3 = asyncio.run(dim64.run(recreate=True))
    assert report3.updated == 1 and store.dimension == 64
    assert all(len(row["vector"]) == 64 for row in store.rows.values())


def test_empty_directory_prunes_all_active_docs_and_embedding_mismatch_is_rejected(tmp_path: Path):
    docs_dir = tmp_path / "kb"
    docs_dir.mkdir()
    (docs_dir / "a.md").write_text(DOC_A, encoding="utf-8")
    embeddings = FakeEmbeddings()
    store = InMemoryVectorStore()
    repository = InMemoryDocStore()
    ingestor = KnowledgeIngestor(
        embeddings=embeddings, vector_store=store, repository=repository,
        docs_dir=docs_dir, max_chars=60, overlap_chars=10,
    )
    asyncio.run(ingestor.run())
    (docs_dir / "a.md").unlink()
    report = asyncio.run(ingestor.run())
    assert report.scanned == 0 and report.deleted == 1 and report.chunks_deleted > 0
    assert store.rows == {} and repository.docs["a.md"].status == "deleted"

    class ShortEmbeddings(FakeEmbeddings):
        async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
            return [[0.0] * self.dimension]  # 故意少返回一条

    (docs_dir / "a.md").write_text(DOC_A, encoding="utf-8")
    bad = KnowledgeIngestor(
        embeddings=ShortEmbeddings(), vector_store=store, repository=repository,
        docs_dir=docs_dir, max_chars=60, overlap_chars=10,
    )
    with pytest.raises(RuntimeError, match="数量不匹配"):
        asyncio.run(bad.run())
    assert store.rows == {} and repository.docs["a.md"].status == "deleted"


def test_no_prune_keeps_manifest_for_missing_file(tmp_path: Path):
    docs_dir = tmp_path / "kb"
    docs_dir.mkdir()
    (docs_dir / "a.md").write_text(DOC_A, encoding="utf-8")
    store = InMemoryVectorStore()
    repository = InMemoryDocStore()
    ingestor = KnowledgeIngestor(
        embeddings=FakeEmbeddings(), vector_store=store, repository=repository,
        docs_dir=docs_dir, max_chars=60, overlap_chars=10,
    )
    asyncio.run(ingestor.run())
    (docs_dir / "a.md").unlink()
    report = asyncio.run(ingestor.run(prune=False))
    assert report.deleted == 0 and repository.docs["a.md"].status == "active"
    assert store.rows != {}
