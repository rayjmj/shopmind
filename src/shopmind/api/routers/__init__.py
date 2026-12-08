"""路由聚合：新增业务域时只需在这里 include。"""

from fastapi import APIRouter

from shopmind.api.routers import (
    analytics,
    approvals,
    auth,
    catalog,
    chat,
    health,
    orders,
    support,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(catalog.router)
api_router.include_router(chat.router)
api_router.include_router(approvals.router)
api_router.include_router(orders.router)
api_router.include_router(analytics.router)
api_router.include_router(support.router)
api_router.include_router(health.router)

__all__ = ["api_router"]
