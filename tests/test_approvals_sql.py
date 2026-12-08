"""审批仓储 / 执行的 SQLite 路径测试。"""

import asyncio
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from shopmind.db.models import (
    Base,
    CustomerRecord,
    OrderRecord,
    ProductRecord,
    TicketRecord,
)
from shopmind.repositories.approvals import ApprovalRepository
from shopmind.schemas import PendingAction, UserInfo
from shopmind.services.approvals import ApprovalService


def test_approval_repository_and_execution():
    async def run() -> None:
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        factory = async_sessionmaker(engine, expire_on_commit=False)
        user = UserInfo(
            sub="oidc-1", name="张三", role="customer", customer_id="u001"
        )
        async with factory() as session:
            session.add_all(
                [
                    CustomerRecord(
                        id="u001", name="张三", role="customer", email="z@example.com"
                    ),
                    ProductRecord(
                        id="P001",
                        title="氨基酸洁面乳",
                        brand="素研",
                        category="美妆护肤",
                        price=Decimal("89.00"),
                        stock=10,
                        attrs={},
                        description="温和清洁",
                    ),
                    OrderRecord(
                        id="O1001",
                        user_id="u001",
                        status="delivered",
                        total_amount=Decimal("89.00"),
                        created_at=datetime.now(UTC),
                    ),
                ]
            )
            await session.commit()

            service = ApprovalService(session)
            created = await service.create_pending(
                user=user,
                session_id="s1",
                pending=PendingAction(
                    action="create_after_sale_ticket",
                    payload={"order_id": "O1001", "reason": "过敏"},
                ),
            )
            assert created.id

            pending = await ApprovalRepository(session).list(user.sub)
            assert [item["id"] for item in pending] == [created.id]

            decided = await service.decide(
                created.id, user=user, decision="approve"
            )
            assert decided["status"] == "executed"
            ticket_id = decided["result"]["ticket_id"]
            ticket = await session.get(TicketRecord, ticket_id)
            assert ticket is not None
            assert ticket.type == "refund"
            assert ticket.status == "queued"
            assert ticket.user_id == "u001"

        await engine.dispose()

    asyncio.run(run())
