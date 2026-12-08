"""初始化演示业务数据（幂等、不覆盖已有行）。

用法：
    uv run python -m shopmind.scripts.seed_demo
"""

import asyncio
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from shopmind.core.config import settings
from shopmind.core.database import create_engine
from shopmind.data.demo import (
    DEMO_ORDERS,
    DEMO_PRODUCTS,
    DEMO_SHIPMENTS,
    DEMO_TICKETS,
)
from shopmind.db.models import (
    Base,
    CustomerRecord,
    OrderItemRecord,
    OrderRecord,
    ProductRecord,
    ShipmentRecord,
    TicketRecord,
)

CUSTOMERS = [
    ("u001", "张三", "customer", "zhangsan@example.com"),
    ("u002", "李四", "customer", "lisi@example.com"),
    ("a001", "分析员小王", "analyst", "analyst@example.com"),
]


async def seed() -> None:
    engine = create_engine()
    if engine is None:
        raise SystemExit("缺少 DATABASE_URL：请先在 .env 中配置 PostgreSQL")
    if not settings.database_dsn:
        raise SystemExit("缺少 DATABASE_URL")

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        for customer_id, name, role, email in CUSTOMERS:
            if await session.get(CustomerRecord, customer_id) is None:
                session.add(
                    CustomerRecord(
                        id=customer_id, name=name, role=role, email=email
                    )
                )

        for product in DEMO_PRODUCTS:
            existing = await session.get(ProductRecord, product["id"])
            if existing is None:
                session.add(
                    ProductRecord(
                        id=product["id"],
                        title=product["title"],
                        brand=product["brand"],
                        category=product["category"],
                        price=Decimal(str(product["price"])),
                        stock=product["stock"],
                        attrs=product["attrs"],
                        description=product["description"],
                        image_url=product.get("image_url"),
                    )
                )
            elif not existing.image_url and product.get("image_url"):
                # 兼容旧库：只补图片，不覆盖已有业务字段
                existing.image_url = product["image_url"]

        for order in DEMO_ORDERS:
            if await session.get(OrderRecord, order["id"]) is None:
                session.add(
                    OrderRecord(
                        id=order["id"],
                        user_id=order["user_id"],
                        status=order["status"],
                        total_amount=Decimal(str(order["total_amount"])),
                        created_at=datetime.fromisoformat(order["created_at"]),
                    )
                )
                for index, item in enumerate(order["items"], start=1):
                    session.add(
                        OrderItemRecord(
                            id=f"{order['id']}-{index}",
                            order_id=order["id"],
                            product_id=item["product_id"],
                            quantity=item["quantity"],
                            unit_price=Decimal(str(item["unit_price"])),
                        )
                    )

        for order_id, shipment in DEMO_SHIPMENTS.items():
            existing = await session.scalar(
                select(ShipmentRecord).where(ShipmentRecord.order_id == order_id)
            )
            if existing is None:
                session.add(
                    ShipmentRecord(
                        id=f"SO{order_id}",
                        order_id=order_id,
                        carrier=shipment["carrier"],
                        tracking_no=shipment["tracking_no"],
                        status=shipment["status"],
                        updated_at=datetime.now().astimezone(),
                    )
                )

        for ticket in DEMO_TICKETS:
            if await session.get(TicketRecord, ticket["id"]) is None:
                session.add(
                    TicketRecord(
                        id=ticket["id"],
                        user_id=ticket["user_id"],
                        order_id=ticket["order_id"],
                        type=ticket["type"],
                        reason=ticket["reason"],
                        status=ticket["status"],
                        created_at=datetime.fromisoformat(ticket["created_at"]),
                    )
                )

        await session.commit()

    await engine.dispose()
    print(
        f"demo seed done: {len(DEMO_PRODUCTS)} products, "
        f"{len(DEMO_ORDERS)} orders"
    )


if __name__ == "__main__":
    asyncio.run(seed())
