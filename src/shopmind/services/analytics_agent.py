"""运营问数 Agent：在受限指标集上回答经营问题。"""

import re

from shopmind.repositories.analytics import AnalyticsRepository
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    Citation,
    Finding,
    Intent,
)

_DAYS_RE = re.compile(r"(\d+)\s*天")
_METRIC_DEFINITIONS = {
    "gmv": "GMV：统计窗口内未取消订单的成交金额总和。",
    "refund_rate": "退款率：统计窗口内退款工单数 / 订单数。",
    "category_gmv": "品类 GMV：按商品类目汇总的成交金额。",
}


class AnalyticsAgent:
    def __init__(self, repository: AnalyticsRepository) -> None:
        self._repository = repository

    async def handle(self, request: AgentRequest) -> AgentResult:
        if request.role != "analyst":
            return AgentResult(
                agent=AgentName.ANALYST,
                intent=Intent.ANALYTICS,
                answer="经营分析只对分析师角色开放，请联系管理员开通权限。",
                confidence=0.2,
            )

        message = request.message
        days = _parse_days(message)
        citations = [
            Citation(
                source="semantic_layer",
                ref="metric_definition",
                title="指标口径",
                snippet="；".join(_METRIC_DEFINITIONS.values()),
            )
        ]

        if "退款" in message:
            data = await self._repository.refunds(days)
            rate = data["refund_rate"] * 100
            answer = (
                f"最近 {days} 天：退款工单 {data['refund_tickets']} 张，"
                f"订单 {data['orders']} 笔，退款率 {rate:.1f}%。"
            )
            return AgentResult(
                agent=AgentName.ANALYST,
                intent=Intent.ANALYTICS,
                answer=answer,
                findings=[Finding(type="metric", title="退款概览", data=data)],
                citations=citations,
                confidence=0.88,
            )

        if any(keyword in message for keyword in ("品类", "分类", "类目")):
            rows = await self._repository.by_category(days)
            lines = [f"最近 {days} 天各品类 GMV："]
            lines.extend(
                f"- {row['category']}：¥{row['gmv']:.2f}" for row in rows
            )
            return AgentResult(
                agent=AgentName.ANALYST,
                intent=Intent.ANALYTICS,
                answer="\n".join(lines) if rows else "统计窗口内没有成交数据。",
                findings=[
                    Finding(
                        type="chart",
                        title=f"最近 {days} 天品类 GMV",
                        data={
                            "chart": "bar",
                            "x": [row["category"] for row in rows],
                            "y": [row["gmv"] for row in rows],
                        },
                    )
                ],
                citations=citations,
                confidence=0.86,
            )

        data = await self._repository.summary(days)
        answer = (
            f"最近 {days} 天：GMV ¥{data['gmv']:.2f}，"
            f"订单 {data['orders']} 笔，客单价 ¥{data['avg_order_value']:.2f}。"
        )
        return AgentResult(
            agent=AgentName.ANALYST,
            intent=Intent.ANALYTICS,
            answer=answer,
            findings=[Finding(type="metric", title="经营概览", data=data)],
            citations=citations,
            confidence=0.88,
        )


def _parse_days(message: str) -> int:
    match = _DAYS_RE.search(message)
    if match:
        return max(1, min(int(match.group(1)), 365))
    if "一周" in message or "7天" in message:
        return 7
    if "一个月" in message or "30天" in message:
        return 30
    return 30
