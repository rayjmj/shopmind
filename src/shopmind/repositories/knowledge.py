"""kb_documents 文档清单仓库：记录知识文档的内容哈希 / 配置指纹 / 入库状态。

表由 Alembic（0008_create_kb_documents）或 `Base.metadata.create_all` 创建。
检测到内容哈希变化或切分/Embedding 配置变化才重新入库；文件被删除时标记 deleted。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from shopmind.db.models import KbDocumentRecord


@dataclass
class KnowledgeDocument:
    doc_id: str
    title: str = ""
    source: str = ""
    content_hash: str = ""
    config_hash: str = ""
    status: str = "active"
    chunk_count: int = 0
    char_count: int = 0
    embedding_provider: str = ""
    embedding_model: str = ""
    embedding_dim: int = 0
    updated_at: datetime | None = None
    ingested_at: datetime | None = None

    @classmethod
    def from_record(cls, record: KbDocumentRecord) -> KnowledgeDocument:
        return cls(
            doc_id=record.doc_id,
            title=record.title or "",
            source=record.source or "",
            content_hash=record.content_hash or "",
            config_hash=record.config_hash or "",
            status=record.status or "active",
            chunk_count=int(record.chunk_count or 0),
            char_count=int(record.char_count or 0),
            embedding_provider=record.embedding_provider or "",
            embedding_model=record.embedding_model or "",
            embedding_dim=int(record.embedding_dim or 0),
            updated_at=record.updated_at,
            ingested_at=record.ingested_at,
        )


class KnowledgeRepository:
    """每条记录独立开 AsyncSession 并提交，适合脚本 / worker 逐文档更新。"""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._factory = session_factory

    async def get(self, doc_id: str) -> KnowledgeDocument | None:
        async with self._factory() as session:
            record = await session.get(KbDocumentRecord, doc_id)
            return KnowledgeDocument.from_record(record) if record is not None else None

    async def list_all(self) -> list[KnowledgeDocument]:
        async with self._factory() as session:
            rows = (
                await session.execute(
                    select(KbDocumentRecord).order_by(KbDocumentRecord.doc_id)
                )
            ).scalars()
            return [KnowledgeDocument.from_record(row) for row in rows]

    async def save(self, document: KnowledgeDocument) -> None:
        async with self._factory() as session:
            record = await session.get(KbDocumentRecord, document.doc_id)
            if record is None:
                record = KbDocumentRecord(doc_id=document.doc_id)
                session.add(record)
            record.title = document.title
            record.source = document.source
            record.content_hash = document.content_hash
            record.config_hash = document.config_hash
            record.status = document.status
            record.chunk_count = document.chunk_count
            record.char_count = document.char_count
            record.embedding_provider = document.embedding_provider
            record.embedding_model = document.embedding_model
            record.embedding_dim = document.embedding_dim
            record.updated_at = document.updated_at or datetime.now(UTC)
            record.ingested_at = document.ingested_at
            await session.commit()


__all__ = ["KnowledgeDocument", "KnowledgeRepository"]
