"""多 Agent 内部契约：请求、结果、引用与待审批动作。"""

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Scope(StrEnum):
    CONSUMER = "consumer"
    ANALYST = "analyst"


class Intent(StrEnum):
    PRE_SALES = "pre_sales"
    AFTER_SALES = "after_sales"
    ANALYTICS = "analytics"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class AgentName(StrEnum):
    SUPERVISOR = "supervisor"
    SHOPPING = "shopping"
    SERVICE = "service"
    ANALYST = "analyst"


class Citation(BaseModel):
    """答案依据：商品、订单、政策或指标口径。"""

    source: str
    ref: str | None = None
    title: str | None = None
    snippet: str | None = None


class Finding(BaseModel):
    """结构化结果，供前端渲染卡片、表格或图表。"""

    type: Literal["product", "order", "policy", "metric", "chart"]
    title: str
    data: dict[str, Any] = Field(default_factory=dict)


class PendingAction(BaseModel):
    """需要人工审批或用户确认的动作。"""

    id: str | None = Field(
        default=None, description="审批单号，前端据此调用 /approvals/{id}/decision"
    )
    action: str
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = True


class ToolCallTrace(BaseModel):
    """一次工具调用的可观测记录，供前端时间线展示。"""

    tool: str
    args: dict[str, Any] = Field(default_factory=dict)
    status: Literal["ok", "error"] = "ok"
    latency_ms: float = 0.0
    result_summary: str = ""


class AgentRequest(BaseModel):
    message: str
    user_id: str
    customer_id: str | None = None
    role: str = "customer"
    scope: Scope = Scope.CONSUMER
    session_id: str = "default"
    context: dict[str, Any] = Field(default_factory=dict)


class AgentResult(BaseModel):
    agent: AgentName
    intent: Intent
    answer: str
    findings: list[Finding] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    pending_action: PendingAction | None = None
    confidence: float = 0.0
    handoff: list[AgentName] = Field(default_factory=list)
    handoff_suggested: bool = Field(
        default=False, description="意图无法解析时建议转人工"
    )
    tool_trace: list[ToolCallTrace] = Field(default_factory=list)
    error_code: str | None = Field(
        default=None, description="可观测的错误码，例如 shopping_timeout"
    )
    error_message: str | None = Field(
        default=None, description="内部错误摘要，面向日志与排障"
    )
    guardrail_flags: list[str] = Field(
        default_factory=list, description="护栏动作记录，例如 input_blocked / system_prompt_leak"
    )
    usage: dict[str, Any] = Field(
        default_factory=dict,
        description="模型用量与成本：prompt/completion token、llm_calls、cost_usd",
    )
    memory_used: list[str] = Field(
        default_factory=list, description="本次回答引用的长期记忆条目（key: value）"
    )

    @property
    def requires_approval(self) -> bool:
        return self.pending_action is not None and self.pending_action.requires_approval
