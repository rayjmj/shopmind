"""聊天接口的请求 / 响应模型。"""

from pydantic import BaseModel, Field

from shopmind.schemas.agent import AgentName, Citation, Finding, Intent, PendingAction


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
    agent: AgentName
    intent: Intent
    citations: list[Citation] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    pending_action: PendingAction | None = None
    requires_approval: bool = False
    handoff: list[AgentName] = Field(default_factory=list)
