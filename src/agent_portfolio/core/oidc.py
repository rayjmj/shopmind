"""OIDC 客户端：Authorization Code + PKCE，交给 Authlib 处理发现与令牌校验。"""

from typing import Any

from authlib.integrations.starlette_client import OAuth
from starlette.requests import Request
from starlette.responses import Response

from agent_portfolio.core.config import settings
from agent_portfolio.core.exceptions import ConfigurationError


class OIDCProvider:
    def __init__(self) -> None:
        self._oauth = OAuth()
        self._registered = False

    @property
    def enabled(self) -> bool:
        return settings.oidc_enabled

    def _client(self) -> Any:
        if not settings.oidc_enabled:
            raise ConfigurationError(
                "OIDC 未配置：请设置 OIDC_ISSUER / OIDC_CLIENT_ID / OIDC_CLIENT_SECRET"
            )
        if not self._registered:
            assert settings.oidc_issuer is not None
            assert settings.oidc_client_id is not None
            assert settings.oidc_client_secret is not None
            self._oauth.register(
                name="oidc",
                server_metadata_url=(
                    f"{settings.oidc_issuer.rstrip('/')}/.well-known/openid-configuration"
                ),
                client_id=settings.oidc_client_id,
                client_secret=settings.oidc_client_secret.get_secret_value(),
                client_kwargs={
                    "scope": settings.oidc_scopes,
                    "code_challenge_method": "S256",
                },
            )
            self._registered = True
        return self._oauth.oidc

    async def authorize_redirect(self, request: Request) -> Response:
        return await self._client().authorize_redirect(
            request, settings.oidc_redirect_uri
        )

    async def authorize_access_token(self, request: Request) -> dict[str, Any]:
        token: dict[str, Any] = await self._client().authorize_access_token(request)
        return token


oidc = OIDCProvider()
