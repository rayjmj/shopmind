"""工具注册表：模型通过 function calling 调用的全部工具。

当前为空。添加工具的三步：
1. 在本目录新建模块，用 `@tool` 装饰函数。函数必须有类型注解和 docstring，
   模型靠名称与 docstring 判断什么时候该调用。
2. 在下面把它加入 TOOLS。
3. 到 `agent/graphs/chat.py` 里 bind_tools，并加上 ToolNode 与条件边。
"""

from langchain_core.tools import BaseTool

TOOLS: list[BaseTool] = []

__all__ = ["TOOLS"]
