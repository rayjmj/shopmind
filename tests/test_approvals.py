"""审批执行、SSE 流式输出与商品图字段的回归测试。"""

import pytest
from fastapi.testclient import TestClient

from shopmind.api.deps import current_user
from shopmind.main import app
from shopmind.schemas import UserInfo

CUSTOMER = UserInfo(
    sub="oidc-u1", name="张三", role="customer", customer_id="u001"
)
OTHER = UserInfo(
    sub="oidc-u2", name="李四", role="customer", customer_id="u002"
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(user: UserInfo) -> None:
    app.dependency_overrides[current_user] = lambda: user


def _pending_approval(client: TestClient, message: str) -> str:
    resp = client.post("/chat", json={"message": message})
    assert resp.status_code == 200
    data = resp.json()
    assert data["requires_approval"] is True
    approval_id = data["pending_action"]["id"]
    assert approval_id
    return approval_id


def test_approve_creates_after_sale_ticket(client):
    _login(CUSTOMER)
    approval_id = _pending_approval(client, "我要申请退货")

    pending = client.get("/approvals")
    assert pending.status_code == 200
    assert any(item["id"] == approval_id for item in pending.json())

    decided = client.post(
        f"/approvals/{approval_id}/decision", json={"decision": "approve"}
    )
    assert decided.status_code == 200
    body = decided.json()
    assert body["status"] == "executed"
    assert str(body["result"]["ticket_id"]).startswith("T-")
    assert body["result"]["type"] == "refund"

    # 同一个审批单不能重复执行
    again = client.post(
        f"/approvals/{approval_id}/decision", json={"decision": "approve"}
    )
    assert again.status_code == 400


def test_reject_does_not_execute(client):
    _login(CUSTOMER)
    approval_id = _pending_approval(client, "这个订单我要投诉")

    decided = client.post(
        f"/approvals/{approval_id}/decision", json={"decision": "reject"}
    )
    assert decided.status_code == 200
    body = decided.json()
    assert body["status"] == "rejected"
    assert body["result"]["message"]


def test_other_user_cannot_decide_approval(client):
    _login(CUSTOMER)
    approval_id = _pending_approval(client, "我要申请退货")

    _login(OTHER)
    resp = client.post(
        f"/approvals/{approval_id}/decision", json={"decision": "approve"}
    )
    assert resp.status_code == 404


def test_chat_stream_returns_sse_events(client):
    _login(CUSTOMER)

    with client.stream(
        "POST", "/chat/stream", json={"message": "我的订单到哪了"}
    ) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join(response.iter_text())

    assert "event: start" in body
    assert "event: meta" in body
    assert "event: delta" in body
    assert "event: result" in body
    assert "event: done" in body
    assert "顺丰" in body
    assert "requires_approval" in body


def test_chat_stream_result_contains_approval_id(client):
    _login(CUSTOMER)

    with client.stream(
        "POST", "/chat/stream", json={"message": "我要申请退货"}
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert '"id": "AP-' in body
    assert '"requires_approval": true' in body


def test_product_exposes_image_url(client):
    resp = client.get("/products/P001")

    assert resp.status_code == 200
    assert resp.json()["image_url"].startswith("https://images.unsplash.com/")
