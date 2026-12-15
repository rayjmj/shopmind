"""知识库入库 CLI：docs/knowledge/*.md → 结构感知切分 → Embedding → Milvus + kb_documents 清单。

用法（在仓库根目录）：
    # 增量（默认）：只处理内容或切分/Embedding 配置变化的文档，并清理已删除文档的向量
    uv run python -m shopmind.scripts.ingest_knowledge
    uv run python -m shopmind.scripts.ingest_knowledge --incremental --docs-dir docs/knowledge

    # 全量重建（忽略哈希跳过；换 Embedding 模型/维度时加 --recreate 重建集合）
    uv run python -m shopmind.scripts.ingest_knowledge --full --recreate

环境变量（.env）：EMBEDDING_PROVIDER=tongyi、DASHSCOPE_API_KEY、DASHSCOPE_EMBEDDING_MODEL=text-embedding-v4、
TONGYI_EMBEDDING_DIM=1024、DATABASE_URL、MILVUS_URI、MILVUS_COLLECTION。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from sqlalchemy.ext.asyncio import async_sessionmaker

from shopmind.core.config import settings
from shopmind.core.database import create_engine
from shopmind.core.milvus import close_milvus_client, create_milvus_client
from shopmind.db.models import Base
from shopmind.repositories.knowledge import KnowledgeRepository
from shopmind.services.embeddings import HashingEmbeddings, get_embedding_provider
from shopmind.services.knowledge import KnowledgeIngestor
from shopmind.services.vector_store import MilvusVectorStore


def _resolve_docs_dir(value: str | None) -> Path:
    candidate = Path(value or settings.knowledge_dir)
    if candidate.is_absolute() or candidate.exists():
        return candidate.resolve()
    repo_root = Path(__file__).resolve().parents[3]
    alternative = repo_root / candidate
    if alternative.exists():
        return alternative
    return candidate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ingest_knowledge",
        description=(
            "将 docs/knowledge 下的 Markdown 知识文档切分、向量化并写入 Milvus（含增量同步）。"
        ),
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--incremental", action="store_true", help="增量模式（默认）：只处理变更文档"
    )
    group.add_argument("--full", action="store_true", help="全量模式：忽略哈希，所有文档重建向量")
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="删除并重建 Milvus 集合（换 Embedding 模型/维度时使用）",
    )
    parser.add_argument(
        "--docs-dir", default=None, help="知识文档目录（默认 settings.knowledge_dir）"
    )
    parser.add_argument(
        "--provider",
        default=None,
        choices=["tongyi", "dashscope", "qwen", "openai", "hash", "auto"],
        help="临时覆盖 EMBEDDING_PROVIDER（默认读 .env）",
    )
    parser.add_argument("--no-prune", action="store_true", help="不清理已删除文档对应的旧向量")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出入库报告")
    return parser


async def run_ingest(args: argparse.Namespace) -> int:
    mode = "full" if args.full else "incremental"
    docs_dir = _resolve_docs_dir(args.docs_dir)
    if not docs_dir.exists():
        print(f"[error] 知识文档目录不存在：{docs_dir}", file=sys.stderr)
        return 2

    embeddings = get_embedding_provider(args.provider)
    if isinstance(embeddings, HashingEmbeddings):
        print(
            "[warn] 当前使用离线哈希向量（伪语义，仅适合测试/离线演示）。"
            " 真实语义检索请在 .env 设置 EMBEDDING_PROVIDER=tongyi 与 DASHSCOPE_API_KEY。",
            file=sys.stderr,
        )

    engine = create_engine()
    if engine is None:
        print("[error] 缺少 DATABASE_URL：请先在 .env 配置 PostgreSQL", file=sys.stderr)
        return 2
    # kb_documents 表幂等创建（等价于 alembic upgrade head 到 0008）
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    client = create_milvus_client()
    if client is None:
        await engine.dispose()
        print(
            "[error] MILVUS_URI 未配置或无法连接 Milvus；"
            "可执行 docker compose -f docker-compose.milvus.yml up -d",
            file=sys.stderr,
        )
        return 2

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    store = MilvusVectorStore(client, settings.milvus_collection)
    repository = KnowledgeRepository(session_factory)
    ingestor = KnowledgeIngestor(
        embeddings=embeddings,
        vector_store=store,
        repository=repository,
        docs_dir=docs_dir,
    )
    try:
        report = await ingestor.run(mode, recreate=args.recreate, prune=not args.no_prune)
    finally:
        close_milvus_client(client)
        await engine.dispose()

    if args.json:
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"知识目录: {docs_dir}")
        print(
            f"Embedding: {ingestor.provider_name} / {ingestor.model_name}"
            f" / dim={ingestor.dimension}"
            f" | 切分: max_chars={ingestor.max_chars}, overlap_chars={ingestor.overlap_chars}"
        )
        print(
            f"Milvus: {settings.milvus_uri} collection={settings.milvus_collection}"
            f" | mode={mode} recreate={args.recreate}"
        )
        print(
            f"扫描 {report.scanned} 篇 | 更新 {report.updated}"
            f" | 跳过未变 {report.unchanged} | 标记删除 {report.deleted}"
            f" | 写入 chunk {report.chunks_upserted} | 删除旧 chunk {report.chunks_deleted}"
            f" | Embedding 调用 {report.embed_calls} 次"
        )
        if report.updated_docs:
            print("本次重算: " + ", ".join(report.updated_docs))
        if report.deleted_docs:
            print("已清理: " + ", ".join(report.deleted_docs))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return asyncio.run(run_ingest(args))


if __name__ == "__main__":
    raise SystemExit(main())
