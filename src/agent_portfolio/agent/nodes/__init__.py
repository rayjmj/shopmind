"""节点层：每个节点只读写状态的一部分，方便单独测试与复用。"""

from agent_portfolio.agent.nodes.chat import make_chat_node

__all__ = ["make_chat_node"]
