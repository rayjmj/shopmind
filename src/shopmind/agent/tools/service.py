"""售后只读工具：`customer_id` 由闭包注入，不暴露给模型。"""

import json
from typing import Any

from langchain_core.tools import BaseTool, tool

from shopmind.repositories.orders import OrderRepository
from shopmind.repositories.policies import search_policies_hybrid


def _dump(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False)


def build_service_tools(
    repository: OrderRepository,
    customer_id: str,
) -> list[BaseTool]:
    """为当前客户构造一组只读工具。

    注意：`customer_id` 不在工具参数 schema 里，避免模型伪造越权参数。
    """

    @tool
    async def list_recent_orders(limit: int = 5) -> str:
        """列出当前客户最近的订单，用于确认“上周那单”“这单”等指代。limit 最多 10。"""
        safe_limit = max(1, min(int(limit), 10))
        orders = await repository.list_orders(customer_id, limit=safe_limit)
        return _dump(
            {
                "orders": [
                    {
                        "id": order["id"],
                        "status": order["status"],
                        "total_amount": order["total_amount"],
                        "created_at": order["created_at"],
                    }
                    for order in orders
                ],
                "count": len(orders),
            }
        )

    @tool
    async def get_shipment(order_id: str) -> str:
        """查询指定订单的物流信息。订单必须属于当前客户。"""
        clean_id = str(order_id).strip()
        order = await repository.get_order(clean_id, customer_id)
        if order is None:
            return _dump({"error": "订单不存在或不属于当前账号"})

        shipment = await repository.get_shipment(clean_id)
        if shipment is None:
            return _dump(
                {
                    "order_id": clean_id,
                    "status": order["status"],
                    "message": "暂无物流记录",
                }
            )
        return _dump(
            {
                "order_id": clean_id,
                "carrier": shipment["carrier"],
                "tracking_no": shipment["tracking_no"],
                "status": shipment["status"],
            }
        )

    @tool
    async def ask_policy(question: str) -> str:
        """查询平台售后政策，例如退货、过敏、运费、退款时效（BM25+向量混合召回后重排）。"""
        policies = await search_policies_hybrid(question)
        return _dump(
            {
                "policies": [
                    {
                        "id": policy["id"],
                        "title": policy["title"],
                        "content": policy["content"],
                        "retrieval": policy.get("retrieval", {}),
                    }
                    for policy in policies
                ],
                "count": len(policies),
            }
        )

    return [list_recent_orders, get_shipment, ask_policy]


__all__ = ["build_service_tools"]
