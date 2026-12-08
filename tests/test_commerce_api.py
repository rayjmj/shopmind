"""商城读接口、运营权限、客服兜底与页面上下文的 API 测试。"""

import pytest
from fastapi.testclient import TestClient

from shopmind.api.deps import current_user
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


def test_products_list_detail_and_categories(client):
    listing = client.get("/products", params={"page_size": 3})
    assert listing.status_code == 200
    data = listing.json()
    assert len(data["items"]) == 3
    assert data["total"] >= 3

    product_id = data["items"][0]["id"]
    detail = client.get(f"/products/{product_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == product_id

    categories = client.get("/categories")
    assert categories.status_code == 200
    assert any(item["name"] == "美妆护肤" for item in categories.json())


def test_products_support_filters(client):
    resp = client.get(
        "/products",
        params={"q": "洗面奶", "category": "美妆护肤", "max_price": 100},
    )

    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()["items"]]
    assert ids == ["P001"]


def test_orders_require_customer_and_hide_other_orders(client):
    assert client.get("/orders").status_code == 401

    _login(CUSTOMER)
    orders = client.get("/orders")
    assert orders.status_code == 200
    assert {order["id"] for order in orders.json()} == {"O1001", "O1002"}

    own = client.get("/orders/O1001")
    assert own.status_code == 200
    assert own.json()["items"][0]["title"]

    other = client.get("/orders/O1015")
    assert other.status_code == 404


def test_analytics_requires_analyst_role(client):
    _login(CUSTOMER)
    assert client.get("/analytics/overview").status_code == 403

    _login(ANALYST)
    resp = client.get("/analytics/overview")

    assert resp.status_code == 200
    data = resp.json()
    assert data["summary"]["days"] == 30
    assert "categories" in data
    assert "trend" in data


def test_support_handoff_returns_demo_ticket(client):
    _login(CUSTOMER)

    resp = client.post(
        "/support/handoff",
        json={"reason": "Agent 无法解决", "order_id": "O1001"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["ticket_id"].startswith("HD-")
    assert data["status"] == "queued"


def test_support_handoff_rejects_other_customers_order(client):
    _login(CUSTOMER)

    resp = client.post(
        "/support/handoff",
        json={"reason": "试探越权", "order_id": "O1015"},
    )

    assert resp.status_code == 404


def test_chat_accepts_product_context_and_returns_confidence(client):
    _login(CUSTOMER)

    resp = client.post(
        "/chat",
        json={
            "message": "这款适合油皮吗",
            "session_id": "ctx-product",
            "context": {"page": "product", "product_id": "P002"},
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "confidence" in data
    assert data["findings"][0]["data"]["id"] == "P002"


def test_chat_accepts_order_context(client):
    _login(CUSTOMER)

    resp = client.post(
        "/chat",
        json={
            "message": "物流到哪了",
            "session_id": "ctx-order",
            "context": {"page": "order", "order_id": "O1002"},
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["findings"][0]["data"]["id"] == "O1002"
