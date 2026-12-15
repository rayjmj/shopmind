"""RAG 知识库入库服务：Markdown → 切分 → Embedding → Milvus，并维护 kb_documents 清单。

增量策略（--incremental，默认）：
1. 对每篇文档算内容哈希 content_hash 和管道指纹 config_hash（Embedding 模型/维度 + 切分参数）；
2. 哈希与指纹都没变且状态 active → 跳过，不调用 Embedding、不写向量库；
3. 变了 → 重新切分（chunk id 确定性），先按 doc_id 删除旧 chunk，再批量 upsert 新 chunk；
4. 文件已从目录删除 → 按 doc_id 清理向量，kb_documents 置 status=deleted；
5. 全量（--full）忽略哈希跳过，所有文档重建（换模型/维度时配 --recreate 重建集合）。
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from shopmind.core.config import settings
from shopmind.repositories.knowledge import KnowledgeDocument
from shopmind.services.chunking import chunk_markdown, embedding_text, extract_title
from shopmind.services.embeddings import EmbeddingProvider


class DocumentStore(Protocol):
    async def get(self, doc_id: str) -> KnowledgeDocument | None: ...

    async def list_all(self) -> list[KnowledgeDocument]: ...

    async def save(self, document: KnowledgeDocument) -> None: ...


class ChunkVectorStore(Protocol):
    def ensure_collection(self, dimension: int, *, recreate: bool = False) -> None: ...

    def upsert(self, records: Sequence[dict[str, Any]]) -> int: ...

    def delete_by_doc(self, doc_id: str) -> int: ...


@dataclass(frozen=True)
class SourceDocument:
    doc_id: str
    title: str
    source: str
    text: str
    content_hash: str


@dataclass
class IngestReport:
    mode: str = "incremental"
    scanned: int = 0
    updated: int = 0
    unchanged: int = 0
    deleted: int = 0
    chunks_upserted: int = 0
    chunks_deleted: int = 0
    embed_calls: int = 0
    updated_docs: list[str] = field(default_factory=list)
    unchanged_docs: list[str] = field(default_factory=list)
    deleted_docs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class KnowledgeIngestor:
    def __init__(
        self,
        *,
        embeddings: EmbeddingProvider,
        vector_store: ChunkVectorStore,
        repository: DocumentStore,
        docs_dir: str | Path,
        max_chars: int | None = None,
        overlap_chars: int | None = None,
    ) -> None:
        self.embeddings = embeddings
        self.vector_store = vector_store
        self.repository = repository
        self.docs_dir = Path(docs_dir)
        self.max_chars = max_chars or settings.knowledge_max_chars
        self.overlap_chars = (
            settings.knowledge_overlap_chars if overlap_chars is None else overlap_chars
        )

    # ---- 元数据 -------------------------------------------------------------
    @property
    def dimension(self) -> int:
        return int(getattr(self.embeddings, "dimension", settings.embedding_dim))

    @property
    def provider_name(self) -> str:
        return str(getattr(self.embeddings, "name", "custom"))

    @property
    def model_name(self) -> str:
        return str(getattr(self.embeddings, "model", type(self.embeddings).__name__))

    @property
    def config_hash(self) -> str:
        raw = json.dumps(
            {
                "provider": self.provider_name,
                "model": self.model_name,
                "dim": self.dimension,
                "max_chars": self.max_chars,
                "overlap_chars": self.overlap_chars,
            },
            sort_keys=True,
        )
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

    # ---- 扫描源文件 ---------------------------------------------------------
    def load_sources(self) -> list[SourceDocument]:
        if not self.docs_dir.exists():
            return []
        documents: list[SourceDocument] = []
        for path in sorted(self.docs_dir.rglob("*.md")):
            relative = path.relative_to(self.docs_dir)
            if any(part.startswith(".") for part in relative.parts):
                continue
            text = path.read_text(encoding="utf-8")
            doc_id = relative.as_posix()
            documents.append(
                SourceDocument(
                    doc_id=doc_id,
                    title=extract_title(text, fallback=path.stem),
                    source=doc_id,
                    text=text,
                    content_hash=_sha256(text),
                )
            )
        return documents

    # ---- 入库主流程 ---------------------------------------------------------
    async def run(
        self,
        mode: str = "incremental",
        *,
        recreate: bool = False,
        prune: bool = True,
    ) -> IngestReport:
        if mode not in ("full", "incremental"):
            raise ValueError("mode 只能是 full 或 incremental")
        report = IngestReport(mode=mode)
        dimension = self.dimension
        self.vector_store.ensure_collection(dimension, recreate=recreate)
        existing = {doc.doc_id: doc for doc in await self.repository.list_all()}
        sources = self.load_sources()
        report.scanned = len(sources)
        now = datetime.now(UTC)
        cfg_hash = self.config_hash
        seen: set[str] = set()

        for source in sources:
            seen.add(source.doc_id)
            previous = existing.get(source.doc_id)
            if (
                mode == "incremental"
                and previous is not None
                and previous.status == "active"
                and previous.content_hash == source.content_hash
                and previous.config_hash == cfg_hash
                and previous.chunk_count > 0
            ):
                report.unchanged += 1
                report.unchanged_docs.append(source.doc_id)
                continue

            chunks = chunk_markdown(
                source.text,
                doc_id=source.doc_id,
                title=source.title,
                max_chars=self.max_chars,
                overlap_chars=self.overlap_chars,
            )
            vectors: list[list[float]] = []
            if chunks:
                vectors = await self.embeddings.embed_documents(
                    [embedding_text(chunk) for chunk in chunks]
                )
                report.embed_calls += 1
            if len(vectors) != len(chunks):
                raise RuntimeError(
                    f"Embedding 数量不匹配：{source.doc_id} 切出 {len(chunks)} 块，"
                    f"返回 {len(vectors)} 条向量"
                )

            removed = self.vector_store.delete_by_doc(source.doc_id)
            report.chunks_deleted += removed
            records = [
                {
                    "id": chunk.id,
                    "vector": list(vector),
                    "text": chunk.text,
                    "doc_id": chunk.doc_id,
                    "title": chunk.title,
                    "chapter": chunk.chapter,
                    "chunk_index": chunk.chunk_index,
                    "source": source.source,
                }
                for chunk, vector in zip(chunks, vectors, strict=True)
            ]
            upserted = self.vector_store.upsert(records) if records else 0
            report.chunks_upserted += upserted
            await self.repository.save(
                KnowledgeDocument(
                    doc_id=source.doc_id,
                    title=source.title,
                    source=source.source,
                    content_hash=source.content_hash,
                    config_hash=cfg_hash,
                    status="active",
                    chunk_count=len(chunks),
                    char_count=sum(chunk.char_count for chunk in chunks),
                    embedding_provider=self.provider_name,
                    embedding_model=self.model_name,
                    embedding_dim=dimension,
                    updated_at=now,
                    ingested_at=now,
                )
            )
            report.updated += 1
            report.updated_docs.append(source.doc_id)

        if prune:
            for doc_id, previous in existing.items():
                if doc_id in seen or previous.status != "active":
                    continue
                report.chunks_deleted += self.vector_store.delete_by_doc(doc_id)
                previous.status = "deleted"
                previous.chunk_count = 0
                previous.updated_at = now
                previous.ingested_at = now
                await self.repository.save(previous)
                report.deleted += 1
                report.deleted_docs.append(doc_id)
        return report


__all__ = [
    "ChunkVectorStore",
    "DocumentStore",
    "IngestReport",
    "KnowledgeIngestor",
    "SourceDocument",
]
