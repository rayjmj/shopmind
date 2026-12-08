"""图运行时：共享 checkpointer，保证同一 session 的多轮历史。"""

from langgraph.checkpoint.base import BaseCheckpointSaver

from shopmind.core.checkpointer import create_checkpointer

_checkpointer: BaseCheckpointSaver = create_checkpointer()


def get_shared_checkpointer() -> BaseCheckpointSaver:
    return _checkpointer


def reset_checkpointer() -> None:
    """测试隔离或切换持久化实现时调用。"""
    global _checkpointer
    _checkpointer = create_checkpointer()
