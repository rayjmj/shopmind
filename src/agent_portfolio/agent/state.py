"""图状态定义：节点之间共享的数据结构。"""

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class ChatState(TypedDict, total=False):
    """对话状态。

    messages 用 add_messages 归约：节点只返回新增消息，框架负责追加并按
    消息 id 去重；配合 checkpointer 就能按 thread_id 实现多轮记忆。
    """

    messages: Annotated[list[AnyMessage], add_messages]
