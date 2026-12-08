"""聊天接口的请求 / 响应模型。"""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, description="用户输入")
    session_id: str = Field(
        default="default",
        min_length=1,
        description="会话标识，对应 LangGraph 的 thread_id",
    )


class ChatResponse(BaseModel):
    answer: str
    session_id: str
