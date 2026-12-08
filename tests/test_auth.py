"""OIDC 登录与鉴权依赖测试（不连接真实 IdP）。"""

import pytest
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient
from pydantic import SecretStr

from agent_portfolio.core.config import settings
from agent_portfolio.core.exceptions import AuthenticationError
from agent_portfolio.core.oidc import oidc
from agent_portfolio.main import app
from agent_portfolio.services.auth import user_from_claims


def test_login_without_oidc_returns_503():
    with TestClient(app) as client:
        assert client.get("/auth/login").status_code == 503


def test_me_returns_anonymous_in_dev():
    with TestClient(app) as client:
        resp = client.get("/auth/me")

    assert resp.status_code == 200
    assert resp.json()["sub"] == "anonymous"


def test_auth_required_blocks_chat(monkeypatch):
    monkeypatch.setattr(settings, "auth_required", True)

    with TestClient(app) as client:
        resp = client.post("/chat", json={"message": "你好"})

    assert resp.status_code == 401
    assert resp.headers["WWW-Authenticate"] == "Bearer"


def test_callback_sets_session_and_logout_clears_it(monkeypatch):
    monkeypatch.setattr(settings, "oidc_issuer", "https://idp.example")
    monkeypatch.setattr(settings, "oidc_client_id", "agent-portfolio")
    monkeypatch.setattr(settings, "oidc_client_secret", SecretStr("secret"))

    async def fake_access_token(_request):
        return {
            "userinfo": {
                "sub": "u1",
                "name": "张三",
                "email": "zhangsan@example.com",
            }
        }

    monkeypatch.setattr(oidc, "authorize_access_token", fake_access_token)

    with TestClient(app) as client:
        resp = client.get("/auth/callback", follow_redirects=False)
        assert resp.status_code == 303

        me = client.get("/auth/me")
        assert me.json()["sub"] == "u1"

        assert client.post("/auth/logout").json() == {"ok": True}
        # OIDC 启用后默认要求登录
        assert client.get("/auth/me").status_code == 401


def test_login_redirects_when_oidc_enabled(monkeypatch):
    monkeypatch.setattr(settings, "oidc_issuer", "https://idp.example")
    monkeypatch.setattr(settings, "oidc_client_id", "agent-portfolio")
    monkeypatch.setattr(settings, "oidc_client_secret", SecretStr("secret"))

    async def fake_redirect(_request):
        return RedirectResponse("https://idp.example/authorize", status_code=302)

    monkeypatch.setattr(oidc, "authorize_redirect", fake_redirect)

    with TestClient(app) as client:
        resp = client.get("/auth/login", follow_redirects=False)

    assert resp.status_code == 302
    assert resp.headers["location"] == "https://idp.example/authorize"


def test_user_from_claims_requires_sub():
    with pytest.raises(AuthenticationError):
        user_from_claims({"name": "没有 sub"})
