"""审批路由：查看待办、同意或拒绝 Agent 提出的高风险动作。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from shopmind.api.deps import approval_service, current_user
from shopmind.schemas import Approval, ApprovalDecision, UserInfo
from shopmind.services.approvals import ApprovalService

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=list[Approval])
async def list_approvals(
    user: Annotated[UserInfo, Depends(current_user)],
    service: Annotated[ApprovalService, Depends(approval_service)],
) -> list[Approval]:
    return [
        Approval.model_validate(record)
        for record in await service.list_pending(user)
    ]


@router.post("/{approval_id}/decision", response_model=Approval)
async def decide_approval(
    approval_id: str,
    decision: ApprovalDecision,
    user: Annotated[UserInfo, Depends(current_user)],
    service: Annotated[ApprovalService, Depends(approval_service)],
) -> Approval:
    record = await service.decide(
        approval_id, user=user, decision=decision.decision
    )
    return Approval.model_validate(record)
