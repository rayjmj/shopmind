"""Agent 节点错误：把底层异常归一成可重试 / 可回显的错误码。"""

import asyncio

from pydantic import ValidationError


class AgentNodeError(Exception):
    """子 Agent 节点执行失败（已耗尽重试）。"""

    def __init__(
        self,
        node: str,
        message: str,
        *,
        timeout: bool = False,
    ) -> None:
        super().__init__(message)
        self.node = node
        self.timeout = timeout

    @property
    def code(self) -> str:
        return f"{self.node}_timeout" if self.timeout else f"{self.node}_failed"


def is_timeout(exc: BaseException) -> bool:
    return isinstance(exc, (asyncio.TimeoutError, TimeoutError))


def is_retryable(exc: BaseException) -> bool:
    """数据校验错误重试也没用；超时与网络/数据库类错误可以重试。"""
    return not isinstance(exc, ValidationError)


__all__ = ["AgentNodeError", "is_retryable", "is_timeout"]
