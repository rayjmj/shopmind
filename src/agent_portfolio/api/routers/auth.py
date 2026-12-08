"""OIDC 登录路由：/auth/login → IdP → /auth/callback → 会话 Cookie。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from agent_portfolio.api.deps import current_user, db_session
from agent_portfolio.core.config import settings
from agent_portfolio.core.exceptions import AuthenticationError
from agent_portfolio.core.oidc import oidc
from agent_portfolio.repositories.users import upsert_user
from agent_portfolio.schemas import UserInfo
from agent_portfolio.services.auth import user_from_claims

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
async def login(request: Request) -> Response:
    """跳转到 IdP；未配置 OIDC 时由异常处理器返回 503。"""
    return await oidc.authorize_redirect(request)


@router.get("/callback")
async def callback(
    request: Request,
    db: Annotated[AsyncSession | None, Depends(db_session)],
) -> RedirectResponse:
    token = await oidc.authorize_access_token(request)
    claims = token.get("userinfo")
    if not isinstance(claims, dict):
        raise AuthenticationError("OIDC 未返回 userinfo")

    user = user_from_claims(claims)
    request.session["user"] = user.model_dump()
    if db is not None:
        await upsert_user(db, user)

    return RedirectResponse(url=settings.frontend_url, status_code=303)


@router.post("/logout")
def logout(request: Request) -> dict[str, bool]:
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: Annotated[UserInfo, Depends(current_user)]) -> UserInfo:
    return user
