"""运营分析路由：角色校验在服务端完成，前端守卫只负责体验。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.api.deps import current_user, db_session
from shopmind.repositories.analytics import AnalyticsRepository
from shopmind.schemas import (
    AnalyticsOverview,
    AnalyticsSummary,
    CategoryGmv,
    RefundSummary,
    TrendPoint,
    UserInfo,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", response_model=AnalyticsOverview)
async def overview(
    user: Annotated[UserInfo, Depends(current_user)],
    session: Annotated[AsyncSession | None, Depends(db_session)],
    days: Annotated[int, Query(ge=1, le=365)] = 30,
) -> AnalyticsOverview:
    if user.role != "analyst":
        raise HTTPException(status_code=403, detail="运营分析仅对分析师开放")

    repository = AnalyticsRepository(session)
    return AnalyticsOverview(
        summary=AnalyticsSummary.model_validate(await repository.summary(days)),
        categories=[
            CategoryGmv.model_validate(row) for row in await repository.by_category(days)
        ],
        refunds=RefundSummary.model_validate(await repository.refunds(days)),
        trend=[
            TrendPoint.model_validate(row) for row in await repository.trend(days)
        ],
    )
