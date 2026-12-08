"""售后只读工具：身份注入、越权拦截与结果格式。"""

import asyncio
import json

from shopmind.agent.tools import build_service_tools
from shopmind.repositories.orders import OrderRepository


def _tool_map(customer_id: str = "u001"):
    tools = build_service_tools(OrderRepository(None), customer_id)
    return {tool.name: tool for tool in tools}


def test_tool_schemas_do_not_expose_customer_id():
    for tool in _tool_map().values():
        assert "customer_id" not in tool.args


def test_list_recent_orders():
    async def run() -> None:
        data = json.loads(
            await _tool_map()["list_recent_orders"].ainvoke({"limit": 5})
        )
        assert data["count"] >= 1
        assert data["orders"][0]["id"].startswith("O")

    asyncio.run(run())


def test_get_shipment_for_own_order():
    async def run() -> None:
        data = json.loads(
            await _tool_map()["get_shipment"].ainvoke({"order_id": "O1001"})
        )
        assert data["carrier"] == "顺丰速运"

    asyncio.run(run())


def test_get_shipment_rejects_other_customer_order():
    async def run() -> None:
        data = json.loads(
            await _tool_map()["get_shipment"].ainvoke({"order_id": "O1015"})
        )
        assert "error" in data

    asyncio.run(run())


def test_ask_policy():
    async def run() -> None:
        data = json.loads(
            await _tool_map()["ask_policy"].ainvoke({"question": "化妆品过敏"})
        )
        assert data["count"] >= 1
        assert data["policies"][0]["content"]

    asyncio.run(run())
