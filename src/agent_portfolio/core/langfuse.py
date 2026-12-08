"""Langfuse 接入：复用同一个客户端与 LangChain callback。

只在配置了 LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY 时启用；
关闭时返回 None，调用方无需分支处理。
"""

import structlog
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from agent_portfolio import __version__
from agent_portfolio.core.config import settings

logger = structlog.get_logger(__name__)

_client: Langfuse | None = None
_handler: CallbackHandler | None = None


def init_langfuse() -> bool:
    """初始化全局客户端；返回是否启用。"""
    global _client, _handler
    if not settings.langfuse_enabled:
        return False
    if _client is not None:
        return True

    assert settings.langfuse_public_key is not None
    assert settings.langfuse_secret_key is not None
    public_key = settings.langfuse_public_key.get_secret_value()

    _client = Langfuse(
        public_key=public_key,
        secret_key=settings.langfuse_secret_key.get_secret_value(),
        host=settings.langfuse_host,
        environment=settings.environment,
        release=f"agent-portfolio@{__version__}",
    )
    _handler = CallbackHandler(public_key=public_key)
    logger.info("langfuse_enabled", host=settings.langfuse_host)
    return True


def get_langfuse_handler() -> CallbackHandler | None:
    """供 ChatService 挂到 LangGraph 的 callbacks 上。"""
    if not settings.langfuse_enabled:
        return None
    init_langfuse()
    return _handler


def shutdown_langfuse() -> None:
    """进程退出前 flush，避免丢失最后一批 trace。"""
    global _client, _handler
    if _client is None:
        return
    _client.flush()
    _client.shutdown()
    _client = None
    _handler = None
