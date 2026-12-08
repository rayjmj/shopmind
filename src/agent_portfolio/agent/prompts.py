"""提示词构造：与节点逻辑分开，方便后续换成模板文件或按场景选择。"""

from langchain_core.messages import SystemMessage

SYSTEM_PROMPT = "你是 agent-portfolio 的演示助手。回答简洁，默认用中文。"


def build_system_message() -> SystemMessage:
    """每次请求重新构造，以后可在此拼接日期、工具列表等动态变量。"""
    return SystemMessage(content=SYSTEM_PROMPT)
