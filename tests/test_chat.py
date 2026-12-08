"""Supervisor 链路测试：路由、跨 Agent 合并、限流与观测。"""

import pytest
from fastapi.testclient import TestClient

from shopmind.api.deps import current_user, rate_limit
from shopmind.main import app
from shopmind.schemas import UserInfo

CUSTOMER = UserInfo(
    sub="oidc-u1", name="张三", role="customer", customer_id="u001"
)
ANALYST = UserInfo(
    sub="oidc-a1", name="分析员", role="analyst", customer_id="a001"
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(user: UserInfo) -> None:
    app.dependency_overrides[current_user] = lambda: user


def test_pre_sales_recommendation(client):
    _login(CUSTOMER)

    resp = client.post(
        "/chat",
        json={"message": "推荐适合油皮的洗面奶，200元以内"},
    )

    data = resp.json()
    assert resp.status_code == 200
    assert data["agent"] == "supervisor"
    assert data["intent"] == "pre_sales"
    assert any(item["type"] == "product" for item in data["findings"])
    assert "洁面" in data["answer"]


def test_after_sales_logistics(client):
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "我的订单到哪了"})

    data = resp.json()
    assert data["intent"] == "after_sales"
    assert "顺丰" in data["answer"]
    assert any(item["type"] == "order" for item in data["findings"])


def test_mixed_intents_require_approval(client):
    _login(CUSTOMER)

    resp = client.post(
        "/chat",
        json={
            "message": "我上周买的洗面奶用了过敏，能退吗？顺便推荐敏感肌能用的面霜"
        },
    )

    data = resp.json()
    assert data["intent"] == "mixed"
    assert data["requires_approval"] is True
    assert data["pending_action"]["action"] == "create_after_sale_ticket"
    assert any(item["type"] == "product" for item in data["findings"])
    assert any(citation["source"] == "policy" for citation in data["citations"])
    assert data["handoff"] == ["shopping", "service"] or set(data["handoff"]) == {
        "shopping",
        "service",
    }


def test_analyst_refund_metrics(client):
    _login(ANALYST)

    resp = client.post("/chat", json={"message": "最近30天退款率"})

    data = resp.json()
    assert data["intent"] == "analytics"
    assert "退款率" in data["answer"]
    assert data["agent"] == "supervisor"


def test_analyst_pre_sales_is_not_forced_to_analytics(client):
    _login(ANALYST)

    resp = client.post(
        "/chat", json={"message": "推荐 200 元以内的油皮洗面奶"}
    )

    data = resp.json()
    assert data["intent"] == "pre_sales"
    assert any(item["type"] == "product" for item in data["findings"])


def test_unknown_intent_suggests_handoff(client):
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "今天天气怎么样"})

    data = resp.json()
    assert data["intent"] == "unknown"
    assert data["handoff_suggested"] is True
    assert "转人工" in data["answer"]


def test_consumer_analytics_is_not_treated_as_handoff(client):
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "最近30天退款率"})

    data = resp.json()
    assert data["intent"] == "unknown"
    assert data["handoff_suggested"] is False
    assert "运营端" in data["answer"]


def test_consumer_cannot_access_analytics(client):
    _login(CUSTOMER)

    resp = client.post("/chat", json={"message": "最近30天退款率"})

    data = resp.json()
    assert data["intent"] == "unknown"
    assert "运营端" in data["answer"]


def test_chat_sets_rate_limit_headers(client):
    resp = client.post("/chat", json={"message": "你好"})

    assert resp.headers["X-RateLimit-Limit"] == "30"
    assert resp.headers["X-RateLimit-Remaining"] == "30"


def test_chat_returns_429_when_rate_limited(client):
    from fastapi import HTTPException

    def deny() -> None:
        raise HTTPException(
            status_code=429,
            detail="too many",
            headers={"Retry-After": "60"},
        )

    app.dependency_overrides[rate_limit] = deny
    resp = client.post("/chat", json={"message": "你好"})

    assert resp.status_code == 429
    assert resp.headers["Retry-After"] == "60"


def test_request_id_is_generated_and_echoed(client):
    generated = client.get("/health")
    assert generated.headers.get("X-Request-ID")

    echoed = client.get("/health", headers={"X-Request-ID": "req-123"})
    assert echoed.headers["X-Request-ID"] == "req-123"


def test_request_log_carries_request_id(client, caplog):
    with caplog.at_level("INFO"):
        client.get("/health", headers={"X-Request-ID": "req-log"})

    assert "req-log" in caplog.text


def test_metrics_endpoint(client):
    client.post("/chat", json={"message": "你好"})

    resp = client.get("/metrics")

    assert resp.status_code == 200
    assert "http_requests_total" in resp.text


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_readiness_reports_disabled_services(client):
    resp = client.get("/health/ready")

    assert resp.status_code == 200
    assert resp.json()["checks"] == {
        "postgres": "disabled",
        "redis": "disabled",
        "milvus": "disabled",
    }
