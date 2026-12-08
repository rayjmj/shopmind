"""Milvus 客户端：未配置 MILVUS_URI 时返回 None。"""

import structlog
from pymilvus import MilvusClient

from agent_portfolio.core.config import settings

logger = structlog.get_logger(__name__)


def create_milvus_client() -> MilvusClient | None:
    if not settings.milvus_uri:
        return None
    token = (
        settings.milvus_token.get_secret_value() if settings.milvus_token else ""
    )
    try:
        client = MilvusClient(uri=settings.milvus_uri, token=token)
    except Exception as exc:  # noqa: BLE001 - 启动时降级，不阻塞应用
        logger.warning("milvus_unavailable", uri=settings.milvus_uri, error=str(exc))
        return None
    logger.info("milvus_connected", uri=settings.milvus_uri)
    return client


def close_milvus_client(client: MilvusClient | None) -> None:
    if client is not None:
        client.close()
