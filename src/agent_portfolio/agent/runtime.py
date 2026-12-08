"""图的生命周期：进程内单例、线程安全编译、测试重置。

上层只依赖 get_chat_graph()，不关心图如何编译、checkpointer 用哪种实现。
"""

from threading import Lock

from langgraph.graph.state import CompiledStateGraph

from agent_portfolio.agent.graphs.chat import build_chat_graph
from agent_portfolio.core.checkpointer import create_checkpointer

_graph: CompiledStateGraph | None = None
_lock = Lock()


def get_chat_graph() -> CompiledStateGraph:
    """首次调用时编译，之后复用（checkpointer 需要跨请求共享）。"""
    global _graph
    if _graph is None:
        with _lock:
            if _graph is None:
                _graph = build_chat_graph(checkpointer=create_checkpointer())
    return _graph


def reset_chat_graph() -> None:
    """丢弃已编译的图：测试隔离，或改完模型 / checkpointer 配置后调用。"""
    global _graph
    with _lock:
        _graph = None
