"""订单 / 物流 / 售后工单读取。"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.data.demo import DEMO_ORDERS, DEMO_PRODUCTS, DEMO_SHIPMENTS, DEMO_TICKETS
from shopmind.db.models import (
    OrderItemRecord,
    OrderRecord,
    ProductRecord,
    ShipmentRecord,
    TicketRecord,
)


def _with_product_titles(order: dict[str, Any]) -> dict[str, Any]:
    titles = {product["id"]: product["title"] for product in DEMO_PRODUCTS}
    return {
        **order,
        "items": [
            {**item, "title": titles.get(item["product_id"])}
            for item in order.get("items", [])
        ],
    }


def _order_to_dict(row: OrderRecord, items: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "status": row.status,
        "total_amount": float(row.total_amount),
        "created_at": row.created_at.isoformat(),
        "items": items,
    }


class OrderRepository:
    def __init__(self, session: AsyncSession | None) -> None:
        self._session = session

    async def list_orders(
        self, customer_id: str, *, limit: int = 5
    ) -> list[dict[str, Any]]:
        if self._session is None:
            rows = [order for order in DEMO_ORDERS if order["user_id"] == customer_id]
            return [
                _with_product_titles(order)
                for order in sorted(
                    rows, key=lambda order: order["created_at"], reverse=True
                )[:limit]
            ]

        result = await self._session.scalars(
            select(OrderRecord)
            .where(OrderRecord.user_id == customer_id)
            .order_by(OrderRecord.created_at.desc())
            .limit(limit)
        )
        return [await self._hydrate(order) for order in result.all()]

    async def get_order(
        self, order_id: str, customer_id: str
    ) -> dict[str, Any] | None:
        if self._session is None:
            order = next(
                (
                    order
                    for order in DEMO_ORDERS
                    if order["id"] == order_id and order["user_id"] == customer_id
                ),
                None,
            )
            return _with_product_titles(order) if order else None

        row = await self._session.get(OrderRecord, order_id)
        if row is None or row.user_id != customer_id:
            return None
        return await self._hydrate(row)

    async def get_shipment(self, order_id: str) -> dict[str, Any] | None:
        if self._session is None:
            return DEMO_SHIPMENTS.get(order_id)
        row = await self._session.scalar(
            select(ShipmentRecord)
            .where(ShipmentRecord.order_id == order_id)
            .order_by(ShipmentRecord.updated_at.desc())
            .limit(1)
        )
        if row is None:
            return None
        return {
            "carrier": row.carrier,
            "tracking_no": row.tracking_no,
            "status": row.status,
        }

    async def get_refund_ticket(
        self, order_id: str, customer_id: str
    ) -> dict[str, Any] | None:
        if self._session is None:
            return next(
                (
                    dict(ticket)
                    for ticket in DEMO_TICKETS
                    if ticket["order_id"] == order_id
                    and ticket["user_id"] == customer_id
                    and ticket["type"] == "refund"
                ),
                None,
            )
        row = await self._session.scalar(
            select(TicketRecord)
            .where(
                TicketRecord.order_id == order_id,
                TicketRecord.user_id == customer_id,
                TicketRecord.type == "refund",
            )
            .order_by(TicketRecord.created_at.desc())
            .limit(1)
        )
        if row is None:
            return None
        return {
            "id": row.id,
            "order_id": row.order_id,
            "type": row.type,
            "reason": row.reason,
            "status": row.status,
        }

    async def _hydrate(self, order: OrderRecord) -> dict[str, Any]:
        assert self._session is not None
        items = await self._session.scalars(
            select(OrderItemRecord).where(OrderItemRecord.order_id == order.id)
        )
        item_list = items.all()
        product_ids = {item.product_id for item in item_list}
        products = {}
        if product_ids:
            result = await self._session.scalars(
                select(ProductRecord).where(ProductRecord.id.in_(product_ids))
            )
            products = {product.id: product.title for product in result.all()}
        item_dicts = [
            {
                "product_id": item.product_id,
                "title": products.get(item.product_id),
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
            }
            for item in item_list
        ]
        return _order_to_dict(order, item_dicts)
