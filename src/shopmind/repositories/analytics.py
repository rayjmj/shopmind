"""经营分析：受限指标查询，避免让模型直接写 SQL。"""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.data.demo import DEMO_ORDERS, DEMO_PRODUCTS, DEMO_TICKETS
from shopmind.db.models import OrderItemRecord, OrderRecord, ProductRecord, TicketRecord


class AnalyticsRepository:
    def __init__(self, session: AsyncSession | None) -> None:
        self._session = session

    async def summary(self, days: int) -> dict[str, Any]:
        if self._session is None:
            demo_orders = _demo_orders(days)
            gmv = sum(order["total_amount"] for order in demo_orders)
            return {
                "days": days,
                "gmv": round(gmv, 2),
                "orders": len(demo_orders),
                "avg_order_value": (
                    round(gmv / len(demo_orders), 2) if demo_orders else 0.0
                ),
            }

        since = datetime.now(UTC) - timedelta(days=days)
        gmv, count = (
            await self._session.execute(
                select(
                    func.coalesce(func.sum(OrderRecord.total_amount), 0),
                    func.count(OrderRecord.id),
                ).where(
                    OrderRecord.created_at >= since,
                    OrderRecord.status != "cancelled",
                )
            )
        ).one()
        total = float(gmv)
        order_total = int(count)
        return {
            "days": days,
            "gmv": round(total, 2),
            "orders": order_total,
            "avg_order_value": (
                round(total / order_total, 2) if order_total else 0.0
            ),
        }

    async def by_category(self, days: int) -> list[dict[str, Any]]:
        if self._session is None:
            since = datetime.now(UTC) - timedelta(days=days)
            prices = {product["id"]: product for product in DEMO_PRODUCTS}
            totals: dict[str, float] = {}
            for order in DEMO_ORDERS:
                created = datetime.fromisoformat(order["created_at"])
                if created < since:
                    continue
                for item in order["items"]:
                    product = prices.get(item["product_id"])
                    if product is None:
                        continue
                    totals[product["category"]] = totals.get(
                        product["category"], 0.0
                    ) + item["quantity"] * item["unit_price"]
            return [
                {"category": category, "gmv": round(value, 2)}
                for category, value in sorted(
                    totals.items(), key=lambda item: item[1], reverse=True
                )
            ]

        since = datetime.now(UTC) - timedelta(days=days)
        result = await self._session.execute(
            select(
                ProductRecord.category,
                func.coalesce(
                    func.sum(OrderItemRecord.quantity * OrderItemRecord.unit_price),
                    0,
                ).label("gmv"),
            )
            .select_from(OrderItemRecord)
            .join(OrderRecord, OrderRecord.id == OrderItemRecord.order_id)
            .join(ProductRecord, ProductRecord.id == OrderItemRecord.product_id)
            .where(
                OrderRecord.created_at >= since,
                OrderRecord.status != "cancelled",
            )
            .group_by(ProductRecord.category)
            .order_by(func.sum(OrderItemRecord.quantity * OrderItemRecord.unit_price).desc())
        )
        return [
            {"category": category, "gmv": round(float(gmv), 2)}
            for category, gmv in result.all()
        ]

    async def trend(self, days: int) -> list[dict[str, Any]]:
        """按天聚合 GMV；数据量小，直接在 Python 侧归并，兼容 SQLite/Postgres。"""
        since = datetime.now(UTC) - timedelta(days=days)
        if self._session is None:
            orders = [
                order
                for order in DEMO_ORDERS
                if order["status"] != "cancelled"
                and datetime.fromisoformat(order["created_at"]) >= since
            ]
        else:
            result = await self._session.scalars(
                select(OrderRecord).where(
                    OrderRecord.created_at >= since,
                    OrderRecord.status != "cancelled",
                )
            )
            orders = [
                {
                    "created_at": order.created_at.isoformat(),
                    "total_amount": float(order.total_amount),
                }
                for order in result.all()
            ]

        totals: dict[str, float] = {}
        for order in orders:
            created = datetime.fromisoformat(order["created_at"])
            if created.tzinfo is None:
                created = created.replace(tzinfo=UTC)
            day = created.date().isoformat()
            totals[day] = totals.get(day, 0.0) + order["total_amount"]
        return [
            {"date": day, "gmv": round(value, 2)}
            for day, value in sorted(totals.items())
        ]

    async def refunds(self, days: int) -> dict[str, Any]:
        if self._session is None:
            since = datetime.now(UTC) - timedelta(days=days)
            tickets = [
                ticket
                for ticket in DEMO_TICKETS
                if ticket["type"] == "refund"
                and datetime.fromisoformat(ticket["created_at"]) >= since
            ]
            demo_orders = _demo_orders(days)
            return {
                "days": days,
                "refund_tickets": len(tickets),
                "orders": len(demo_orders),
                "refund_rate": (
                    round(len(tickets) / len(demo_orders), 4)
                    if demo_orders
                    else 0.0
                ),
            }

        since = datetime.now(UTC) - timedelta(days=days)
        refund_count = await self._session.scalar(
            select(func.count(TicketRecord.id)).where(
                TicketRecord.type == "refund",
                TicketRecord.created_at >= since,
            )
        )
        order_count = await self._session.scalar(
            select(func.count(OrderRecord.id)).where(
                OrderRecord.created_at >= since,
                OrderRecord.status != "cancelled",
            )
        )
        refunds = int(refund_count or 0)
        order_total = int(order_count or 0)
        return {
            "days": days,
            "refund_tickets": refunds,
            "orders": order_total,
            "refund_rate": round(refunds / order_total, 4) if order_total else 0.0,
        }


def _demo_orders(days: int) -> list[dict[str, Any]]:
    since = datetime.now(UTC) - timedelta(days=days)
    return [
        order
        for order in DEMO_ORDERS
        if order["status"] != "cancelled"
        and datetime.fromisoformat(order["created_at"]) >= since
    ]
