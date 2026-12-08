"""认证相关的数据契约。"""

from pydantic import BaseModel


class UserInfo(BaseModel):
    """登录用户的最小信息，同时用于 session cookie 与 /auth/me。"""

    sub: str
    name: str
    email: str | None = None
    role: str = "customer"
    customer_id: str | None = None
