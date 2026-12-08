"""售前 Agent：把自然语言需求变成商品筛选与推荐。"""

import re

from shopmind.repositories.catalog import CatalogRepository
from shopmind.schemas import (
    AgentName,
    AgentRequest,
    AgentResult,
    Citation,
    Finding,
    Intent,
)

_PRICE_RE = re.compile(r"(\d+)\s*(?:元|块)?\s*(?:以内|以下)")
_SKIN_TYPES = ("油皮", "干皮", "敏感肌", "混合", "痘肌")
_CATEGORIES = (
    "美妆护肤",
    "数码配件",
    "家居日用",
    "食品饮料",
    "运动户外",
    "母婴用品",
    "服饰鞋包",
)
_CATEGORY_ALIASES = {
    "数码": "数码配件",
    "家居": "家居日用",
    "食品": "食品饮料",
    "运动": "运动户外",
    "母婴": "母婴用品",
    "服饰": "服饰鞋包",
}


class CatalogService:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    async def recommend(self, request: AgentRequest) -> AgentResult:
        message = request.message
        price_match = _PRICE_RE.search(message)
        max_price = float(price_match.group(1)) if price_match else None
        skin_type = next((item for item in _SKIN_TYPES if item in message), None)
        category = next((item for item in _CATEGORIES if item in message), None)
        if category is None:
            category = next(
                (
                    full_name
                    for alias, full_name in _CATEGORY_ALIASES.items()
                    if alias in message
                ),
                None,
            )

        products = await self._repository.search(
            query=message,
            category=category,
            max_price=max_price,
            skin_type=skin_type,
            top_k=3,
        )
        focus_id = request.context.get("product_id")
        if focus_id:
            focus = await self._repository.get(str(focus_id))
            if focus is not None:
                products = [focus, *[item for item in products if item["id"] != focus["id"]]][:3]
        if not products:
            return AgentResult(
                agent=AgentName.SHOPPING,
                intent=Intent.PRE_SALES,
                answer="没有找到符合条件的商品，可以放宽预算或换个关键词再试试。",
                confidence=0.4,
            )

        filters = []
        if skin_type:
            filters.append(f"适合{skin_type}")
        if max_price is not None:
            filters.append(f"{max_price:.0f} 元以内")
        prefix = "、".join(filters)
        lines = [
            f"根据你的需求（{prefix}），我挑了这几款：" if prefix else "我挑了这几款："
        ]
        for index, product in enumerate(products, start=1):
            lines.append(
                f"{index}. {product['title']}（{product['brand']}）"
                f" ¥{product['price']:.0f}，库存 {product['stock']}"
            )
        lines.append("需要我对比其中两款，或按预算再筛吗？")

        return AgentResult(
            agent=AgentName.SHOPPING,
            intent=Intent.PRE_SALES,
            answer="\n".join(lines),
            findings=[
                Finding(type="product", title=product["title"], data=product)
                for product in products
            ],
            citations=[
                Citation(
                    source="catalog",
                    ref=product["id"],
                    title=product["title"],
                    snippet=product["description"],
                )
                for product in products
            ],
            confidence=0.85,
        )
