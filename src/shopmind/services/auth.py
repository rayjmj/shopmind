"""认证用例：把 OIDC claims 转成应用用户。"""

from collections.abc import Mapping
from typing import Any

from shopmind.core.exceptions import AuthenticationError
from shopmind.schemas import UserInfo


def user_from_claims(claims: Mapping[str, Any]) -> UserInfo:
    """只信任 IdP 提供的 sub；role 与客户映射来自受控的 IdP 属性。"""
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise AuthenticationError("OIDC 返回的 token 缺少 sub")

    email = claims.get("email")
    name = claims.get("name") or claims.get("preferred_username") or email or sub

    role = claims.get("role")
    if not isinstance(role, str) or role not in {"customer", "analyst"}:
        realm_access = claims.get("realm_access")
        roles = realm_access.get("roles", []) if isinstance(realm_access, dict) else []
        role = "analyst" if "analyst" in roles else "customer"

    customer_id = claims.get("customer_id")
    return UserInfo(
        sub=sub,
        name=str(name),
        email=email if isinstance(email, str) else None,
        role=role,
        customer_id=customer_id if isinstance(customer_id, str) else None,
    )
