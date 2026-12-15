"""售后工具：只读查询 + 待审批动作提案。

- `customer_id` 由闭包注入，不出现在工具参数 schema 里，模型无法伪造越权参数；
- 写操作（创建售后工单、转人工）在这里只生成 pending_action 提案，不直接落库，
  必须由用户在审批接口确认后才执行。
"""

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
    """为当前客户构造售后工具集（查询类 + 审批提案类）。"""

    async def _proposal(action: str, order_id: str, reason: str) -> str:
        """校验订单归属后生成待审批动作；不写库。"""
        clean_id = str(order_id or "").strip()
        text = str(reason or "").strip()[:500]
        if clean_id:
            order = await repository.get_order(clean_id, customer_id)
            if order is None:
                return _dump({"error": "订单不存在或不属于当前账号"})
        return _dump(
            {
                "pending_action": {
                    "action": action,
                    "payload": {"order_id": clean_id, "reason": text},
                    "requires_approval": True,
                },
                "message": "已生成待审批动作，尚未执行；需要用户确认后才会真正提交。",
            }
        )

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
    async def get_order_detail(order_id: str) -> str:
        """查询当前客户指定订单的详情：状态、金额、下单时间与商品明细。"""
        clean_id = str(order_id).strip()
        order = await repository.get_order(clean_id, customer_id)
        if order is None:
            return _dump({"error": "订单不存在或不属于当前账号"})
        return _dump(
            {
                "order": {
                    "id": order["id"],
                    "status": order["status"],
                    "total_amount": order["total_amount"],
                    "created_at": order["created_at"],
                    "items": [
                        {
                            "title": item.get("title"),
                            "quantity": item.get("quantity"),
                            "unit_price": item.get("unit_price"),
                        }
                        for item in order.get("items", [])
                    ],
                }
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
    async def get_refund_status(order_id: str) -> str:
        """查询指定订单是否已有退款 / 售后工单及其状态（如 pending_approval、approved）。"""
        clean_id = str(order_id).strip()
        order = await repository.get_order(clean_id, customer_id)
        if order is None:
            return _dump({"error": "订单不存在或不属于当前账号"})
        ticket = await repository.get_refund_ticket(clean_id, customer_id)
        if ticket is None:
            return _dump({"order_id": clean_id, "refund_ticket": None})
        return _dump(
            {
                "order_id": clean_id,
                "refund_ticket": {
                    "id": ticket.get("id"),
                    "status": ticket.get("status"),
                    "reason": ticket.get("reason"),
                },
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

    @tool
    async def propose_after_sale_ticket(order_id: str, reason: str) -> str:
        """为用户确认订单后的退货 / 退款 / 售后申请生成待审批工单提案。

        只生成 pending_action（action=create_after_sale_ticket），不会直接创建工单；
        必须由用户在审批接口确认后才会真正提交。调用前请先确认订单归属与售后政策。
        """
        return await _proposal("create_after_sale_ticket", order_id, reason)

    @tool
    async def escalate_to_human(order_id: str = "", reason: str = "") -> str:
        """在用户投诉、情绪激烈或明确要求转人工时，生成转人工待审批提案（待用户确认后执行）。"""
        return await _proposal("escalate_to_human", order_id, reason)

    return [
        list_recent_orders,
        get_order_detail,
        get_shipment,
        get_refund_status,
        ask_policy,
        propose_after_sale_ticket,
        escalate_to_human,
    ]


__all__ = ["build_service_tools"]
