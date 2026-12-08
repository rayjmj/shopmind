"""Checkpoint 状态读取与中断恢复测试。"""

import asyncio

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from shopmind.api.deps import current_user
from shopmind.core.checkpointer import open_checkpointer
from shopmind.main import app
from shopmind.schemas import UserInfo

CUSTOMER = UserInfo(
    sub="oidc-u1", name="张三", role="customer", customer_id="u001"
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(user: UserInfo) -> None:
    app.dependency_overrides[current_user] = lambda: user


def test_chat_state_contains_messages_and_final(client):
    _login(CUSTOMER)
    session_id = "state-1"

    chat = client.post(
        "/chat",
        json={"message": "我的订单到哪了", "session_id": session_id},
    )
    assert chat.status_code == 200

    state = client.get("/chat/state", params={"session_id": session_id})

    assert state.status_code == 200
    data = state.json()
    assert data["has_state"] is True
    assert data["next"] == []
    assert data["request"]["session_id"] == session_id
    assert any(
        message["role"] == "human" and "订单" in message["content"]
        for message in data["messages"]
    )
    assert data["final"]["answer"]


def test_resume_completed_session_returns_final(client):
    _login(CUSTOMER)
    session_id = "resume-1"

    first = client.post(
        "/chat",
        json={"message": "我的订单到哪了", "session_id": session_id},
    ).json()

    resumed = client.post(
        "/chat/resume", json={"session_id": session_id}
    )

    assert resumed.status_code == 200
    data = resumed.json()
    assert data["resumed"] is False
    assert data["answer"] == first["answer"]


def test_resume_missing_session_returns_404(client):
    _login(CUSTOMER)

    resp = client.post(
        "/chat/resume", json={"session_id": "missing-session"}
    )

    assert resp.status_code == 404


def test_state_missing_session_returns_empty(client):
    _login(CUSTOMER)

    resp = client.get(
        "/chat/state", params={"session_id": "missing-session"}
    )

    assert resp.status_code == 200
    assert resp.json()["has_state"] is False


def test_open_checkpointer_falls_back_to_memory(monkeypatch):
    # conftest 已清空 DATABASE_URL，应走进程内实现
    monkeypatch.setattr("shopmind.core.config.settings.database_url", None)

    async def run() -> None:
        async with open_checkpointer() as checkpointer:
            assert isinstance(checkpointer, InMemorySaver)

    asyncio.run(run())
