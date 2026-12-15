"""售后 Agent：订单、物流、政策问答与待审批动作。"""

import re

from shopmind.repositories.orders import OrderRepository
from shopmind.repositories.policies import search_policies_hybrid
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    Citation,
    Finding,
    Intent,
    PendingAction,
)

_ORDER_ID_RE = re.compile(r"\b(O\d{3,})\b", re.IGNORECASE)
_LOGISTICS = ("物流", "快递", "发货", "到哪", "运输")
_AFTER_SALES = ("退", "售后", "退款", "过敏", "换货", "维修")
_COMPLAINT = ("投诉", "差评", "赔偿", "人工")


class ServiceAgent:
    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    async def handle(self, request: AgentRequest) -> AgentResult:
        if not request.customer_id:
            return AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer="当前账号还没有绑定业务客户 ID，暂时无法查询订单。",
                confidence=0.3,
            )

        message = request.message
        match = _ORDER_ID_RE.search(message)
        context_order_id = request.context.get("order_id")
        order_id = match.group(1) if match else context_order_id
        orders = await self._repository.list_orders(request.customer_id, limit=5)
        if order_id:
            order = await self._repository.get_order(
                str(order_id), request.customer_id
            )
        elif any(keyword in message for keyword in _LOGISTICS):
            # 没有指定订单号时，优先选一笔有物流记录的订单
            order = None
            for candidate in orders:
                if await self._repository.get_shipment(candidate["id"]):
                    order = candidate
                    break
            if order is None:
                order = orders[0] if orders else None
        else:
            order = orders[0] if orders else None

        if order_id and order is None:
            return AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer="没有找到这笔订单，请确认订单号是否属于当前账号。",
                confidence=0.2,
            )
        if order is None:
            return AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer="当前账号下还没有订单记录。",
                confidence=0.3,
            )

        if any(keyword in message for keyword in _LOGISTICS):
            shipment = await self._repository.get_shipment(order["id"])
            answer = f"订单 {order['id']} 当前状态是「{order['status']}」。"
            if shipment:
                answer += (
                    f"\n物流：{shipment['carrier']}，{shipment['tracking_no']}，"
                    f"最新状态「{shipment['status']}」。"
                )
            return AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer=answer,
                findings=[Finding(type="order", title=order["id"], data=order)],
                citations=[
                    Citation(
                        source="orders",
                        ref=order["id"],
                        title=f"订单 {order['id']}",
                        snippet=f"状态 {order['status']}，金额 ¥{order['total_amount']:.2f}",
                    )
                ],
                confidence=0.9,
            )

        if any(keyword in message for keyword in _COMPLAINT):
            return AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer="很抱歉给你带来不好的体验。我可以帮你转人工处理，需要你确认后提交。",
                pending_action=PendingAction(
                    action="escalate_to_human",
                    payload={"order_id": order["id"], "reason": message},
                ),
                confidence=0.7,
            )

        if any(keyword in message for keyword in _AFTER_SALES):
            policies = await search_policies_hybrid(message)
            existing = await self._repository.get_refund_ticket(
                order["id"], request.customer_id
            )
            if existing:
                answer = (
                    f"订单 {order['id']} 已有一张退款工单 {existing['id']}，"
                    f"当前状态「{existing['status']}」，不需要重复提交。"
                )
                pending = None
            else:
                answer = (
                    f"订单 {order['id']} 可以申请售后。根据政策，"
                    + (policies[0]["content"] if policies else "需满足平台售后条件。")
                    + "\n如果确认，我会创建售后工单，提交前需要你同意。"
                )
                pending = PendingAction(
                    action="create_after_sale_ticket",
                    payload={"order_id": order["id"], "reason": message},
                )
            return AgentResult(
                agent=AgentName.SERVICE,
                intent=Intent.AFTER_SALES,
                answer=answer,
                findings=[
                    Finding(type="order", title=order["id"], data=order),
                    *[
                        Finding(type="policy", title=policy["title"], data=policy)
                        for policy in policies
                    ],
                ],
                citations=[
                    Citation(
                        source="orders",
                        ref=order["id"],
                        title=f"订单 {order['id']}",
                    ),
                    *[
                        Citation(
                            source="policy",
                            ref=policy["id"],
                            title=policy["title"],
                            snippet=policy["content"],
                        )
                        for policy in policies
                    ],
                ],
                pending_action=pending,
                confidence=0.8,
            )

        lines = [f"你最近有 {len(orders)} 笔订单："]
        for item in orders:
            lines.append(
                f"- {item['id']}｜{item['status']}｜¥{item['total_amount']:.2f}"
            )
        lines.append("可以告诉我想查哪一笔，或直接说订单号。")
        return AgentResult(
            agent=AgentName.SERVICE,
            intent=Intent.AFTER_SALES,
            answer="\n".join(lines),
            findings=[
                Finding(type="order", title=item["id"], data=item) for item in orders
            ],
            citations=[
                Citation(source="orders", ref=item["id"], title=f"订单 {item['id']}")
                for item in orders
            ],
            confidence=0.75,
        )
