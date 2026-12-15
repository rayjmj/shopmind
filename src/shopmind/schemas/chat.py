"""聊天接口的请求 / 响应模型。"""

from typing import Any, Literal

from pydantic import BaseModel, Field

from shopmind.schemas.agent import (
    AgentName,
    Citation,
    Finding,
    Intent,
    PendingAction,
    ToolCallTrace,
)


class ChatContext(BaseModel):
    """前端页面上下文，让 Agent 知道用户正在看哪款商品/哪笔订单。"""

    page: Literal["home", "product", "order", "ops"] | None = None
    product_id: str | None = None
    order_id: str | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, description="用户输入")
    session_id: str = Field(
        default="default",
        min_length=1,
        description="会话标识，后端会与用户身份组合成 thread_id",
    )
    context: ChatContext | None = Field(
        default=None, description="当前页面上下文，可选"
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
    confidence: float = 0.0
    handoff_suggested: bool = False
    tool_trace: list[ToolCallTrace] = Field(default_factory=list)
    error_code: str | None = None
    error_message: str | None = None
    guardrail_flags: list[str] = Field(default_factory=list)
    usage: dict[str, Any] = Field(default_factory=dict)
    memory_used: list[str] = Field(default_factory=list)


class ChatMessageView(BaseModel):
    role: str
    content: str


class ChatStateResponse(BaseModel):
    """`/chat/state` 返回的 checkpoint 快照。"""

    session_id: str
    has_state: bool
    next: list[str] = Field(default_factory=list)
    request: dict[str, Any] | None = None
    messages: list[ChatMessageView] = Field(default_factory=list)
    final: dict[str, Any] | None = None


class ChatResumeRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1)


class ChatResumeResponse(ChatResponse):
    resumed: bool = Field(
        default=False,
        description="true 表示从 checkpoint 继续执行；false 表示会话已完成",
    )
