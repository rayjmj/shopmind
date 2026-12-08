"""OIDC 登录路由：/auth/login → IdP → /auth/callback → 会话 Cookie。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.api.deps import current_user, db_session
from shopmind.core.config import settings
from shopmind.core.exceptions import AuthenticationError
from shopmind.core.oidc import oidc
from shopmind.repositories.customers import resolve_customer_profile
from shopmind.repositories.users import upsert_user
from shopmind.schemas import UserInfo
from shopmind.services.auth import user_from_claims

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
    if db is not None:
        user = await resolve_customer_profile(db, user)
        await upsert_user(db, user)
    request.session["user"] = user.model_dump()

    redirect_url = (
        f"{settings.frontend_url.rstrip('/')}/"
        f"{settings.post_login_path.lstrip('/')}"
    )
    return RedirectResponse(url=redirect_url, status_code=303)


@router.post("/logout")
def logout(request: Request) -> dict[str, bool]:
    request.session.clear()
    return {"ok": True}


@router.get("/session")
def session_info(request: Request) -> dict[str, object]:
    """给前端判断登录态用：未登录也返回 200，避免浏览器控制台报 401。"""
    data = request.session.get("user")
    return {
        "authenticated": isinstance(data, dict),
        "user": data if isinstance(data, dict) else None,
    }


@router.get("/me")
def me(user: Annotated[UserInfo, Depends(current_user)]) -> UserInfo:
    return user
