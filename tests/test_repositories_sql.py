"""SQL 仓储测试：用 SQLite 覆盖真实查询路径。"""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from shopmind.db.models import (
    Base,
    CustomerRecord,
    OrderItemRecord,
    OrderRecord,
    ProductRecord,
    ShipmentRecord,
    TicketRecord,
)
from shopmind.repositories.analytics import AnalyticsRepository
from shopmind.repositories.catalog import CatalogRepository
from shopmind.repositories.customers import resolve_customer_profile
from shopmind.repositories.orders import OrderRepository
from shopmind.schemas import UserInfo


def test_sql_repositories():
    async def run() -> None:
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        factory = async_sessionmaker(engine, expire_on_commit=False)
        now = datetime.now(UTC)
        async with factory() as session:
            session.add_all(
                [
                    CustomerRecord(
                        id="u001",
                        name="张三",
                        role="customer",
                        email="zhangsan@example.com",
                    ),
                    ProductRecord(
                        id="P001",
                        title="氨基酸洁面乳",
                        brand="素研",
                        category="美妆护肤",
                        price=Decimal("89.00"),
                        stock=10,
                        attrs={"适用肤质": ["油皮"]},
                        description="温和清洁",
                    ),
                    ProductRecord(
                        id="P003",
                        title="清爽防晒乳",
                        brand="日光纪",
                        category="美妆护肤",
                        price=Decimal("159.00"),
                        stock=5,
                        attrs={"适用肤质": ["油皮"]},
                        description="清爽防晒",
                    ),
                    OrderRecord(
                        id="O1001",
                        user_id="u001",
                        status="delivered",
                        total_amount=Decimal("248.00"),
                        created_at=now - timedelta(days=2),
                    ),
                    OrderRecord(
                        id="O1002",
                        user_id="u002",
                        status="paid",
                        total_amount=Decimal("159.00"),
                        created_at=now - timedelta(days=1),
                    ),
                    OrderItemRecord(
                        id="I1",
                        order_id="O1001",
                        product_id="P001",
                        quantity=1,
                        unit_price=Decimal("89.00"),
                    ),
                    OrderItemRecord(
                        id="I2",
                        order_id="O1001",
                        product_id="P003",
                        quantity=1,
                        unit_price=Decimal("159.00"),
                    ),
                    ShipmentRecord(
                        id="S1",
                        order_id="O1001",
                        carrier="顺丰速运",
                        tracking_no="SF1",
                        status="已签收",
                        updated_at=now,
                    ),
                    TicketRecord(
                        id="T1",
                        user_id="u001",
                        order_id="O1001",
                        type="refund",
                        reason="过敏",
                        status="pending_approval",
                        created_at=now - timedelta(days=1),
                    ),
                ]
            )
            await session.commit()

            resolved = await resolve_customer_profile(
                session,
                UserInfo(
                    sub="oidc-1",
                    name="张三",
                    email="zhangsan@example.com",
                ),
            )
            assert resolved.customer_id == "u001"
            assert resolved.role == "customer"

            catalog = CatalogRepository(session)
            products = await catalog.search(
                query="洗面奶", skin_type="油皮", max_price=200
            )
            assert [product["id"] for product in products] == ["P001"]

            orders = OrderRepository(session)
            assert await orders.get_order("O1001", "u001") is not None
            assert await orders.get_order("O1001", "u002") is None
            shipment = await orders.get_shipment("O1001")
            assert shipment is not None and shipment["carrier"] == "顺丰速运"
            ticket = await orders.get_refund_ticket("O1001", "u001")
            assert ticket is not None and ticket["status"] == "pending_approval"

            analytics = AnalyticsRepository(session)
            summary = await analytics.summary(30)
            assert summary["orders"] == 2
            assert summary["gmv"] == 407.0
            by_category = await analytics.by_category(30)
            assert by_category[0]["category"] == "美妆护肤"
            refunds = await analytics.refunds(30)
            assert refunds["refund_tickets"] == 1
            assert refunds["refund_rate"] == 0.5

        await engine.dispose()

    asyncio.run(run())
