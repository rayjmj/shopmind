"""路由聚合：新增业务域时只需在这里 include。"""

from fastapi import APIRouter

from agent_portfolio.api.routers import auth, chat, health

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(chat.router)
api_router.include_router(health.router)

__all__ = ["api_router"]
