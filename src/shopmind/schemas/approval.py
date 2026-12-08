"""审批接口的数据契约：列表、决策与执行结果。"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class Approval(BaseModel):
    """一条待审批动作。"""

    id: str
    user_id: str
    session_id: str = "default"
    action: str
    payload: dict[str, Any] = Field(default_factory=dict)
    status: str
    result: dict[str, Any] | None = None
    created_at: str | None = None
    decided_at: str | None = None


class ApprovalDecision(BaseModel):
    decision: Literal["approve", "reject"] = Field(
        description="approve 执行动作，reject 拒绝动作"
    )
