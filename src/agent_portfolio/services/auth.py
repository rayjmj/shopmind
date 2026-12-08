"""认证用例：把 OIDC claims 转成应用用户。"""

from collections.abc import Mapping
from typing import Any

from agent_portfolio.core.exceptions import AuthenticationError
from agent_portfolio.schemas import UserInfo


def user_from_claims(claims: Mapping[str, Any]) -> UserInfo:
    """只信任 IdP 提供的 sub；name/email 用于展示，不作为身份键。"""
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise AuthenticationError("OIDC 返回的 token 缺少 sub")

    email = claims.get("email")
    name = (
        claims.get("name")
        or claims.get("preferred_username")
        or email
        or sub
    )
    return UserInfo(
        sub=sub,
        name=str(name),
        email=email if isinstance(email, str) else None,
    )
