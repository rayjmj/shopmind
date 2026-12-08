"""进程内 checkpointer 兜底。

应用启动时会通过 `core.checkpointer.open_checkpointer` 注入真实后端
（PostgreSQL 或内存）；这里只服务于没有 app lifespan 的测试/脚本。
"""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

_FALLBACK: BaseCheckpointSaver = InMemorySaver()


def get_fallback_checkpointer() -> BaseCheckpointSaver:
    return _FALLBACK
