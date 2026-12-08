"""LangGraph 会话记忆（checkpointer）。

演示阶段用进程内 InMemorySaver：零外部依赖，进程重启即丢。
以后接 PostgreSQL 时只改这个函数，图与路由代码不用动。
"""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver


def create_checkpointer() -> BaseCheckpointSaver:
    """返回保存对话历史的后端。"""
    return InMemorySaver()
