"""商品检索：结构化过滤 + 关键词匹配；生产环境可替换为 Milvus 向量召回。"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.data.demo import DEMO_PRODUCTS
from shopmind.db.models import ProductRecord

KEYWORD_ALIASES: dict[str, tuple[str, ...]] = {
    "洗面奶": ("洗面奶", "洁面"),
    "洁面": ("洁面",),
    "防晒": ("防晒",),
    "精华": ("精华",),
    "面霜": ("面霜",),
    "散粉": ("散粉",),
    "键盘": ("键盘",),
    "控油": ("控油",),
    "保湿": ("保湿",),
    "修护": ("修护",),
}


def _to_dict(row: ProductRecord) -> dict[str, Any]:
    return {
        "id": row.id,
        "title": row.title,
        "brand": row.brand,
        "category": row.category,
        "price": float(row.price),
        "stock": row.stock,
        "attrs": dict(row.attrs or {}),
        "description": row.description,
        "image_url": row.image_url,
    }


def _tokens(query: str) -> list[str]:
    tokens: list[str] = []
    for keyword, aliases in KEYWORD_ALIASES.items():
        if keyword in query:
            tokens.extend(aliases)
    return list(dict.fromkeys(tokens))


class CatalogRepository:
    def __init__(self, session: AsyncSession | None) -> None:
        self._session = session

    async def search(
        self,
        *,
        query: str,
        category: str | None = None,
        max_price: float | None = None,
        skin_type: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        rows = await self._rows(category=category, max_price=max_price)
        tokens = _tokens(query)
        matched: list[dict[str, Any]] = []
        for product in rows:
            if max_price is not None and product["price"] > max_price:
                continue
            if category and product["category"] != category:
                continue
            if skin_type and skin_type not in product["attrs"].get("适用肤质", []):
                continue
            text = f"{product['title']} {product['description']} {product['attrs']}"
            if tokens and not any(token in text for token in tokens):
                continue
            matched.append(product)
        return matched[:top_k]

    async def browse(
        self,
        *,
        query: str = "",
        category: str | None = None,
        max_price: float | None = None,
        skin_type: str | None = None,
        sort: str = "new",
        page: int = 1,
        page_size: int = 12,
        in_stock: bool = True,
    ) -> tuple[list[dict[str, Any]], int]:
        """商城列表：关键词 + 结构化筛选 + 排序 + 分页。"""
        rows = await self._rows(category=category, max_price=max_price)
        tokens = _tokens(query)
        if not tokens and query.strip():
            # 商城搜索允许任意关键词（如“耳机”），不只依赖 Agent 的别名表
            tokens = [query.strip()]
        matched: list[dict[str, Any]] = []
        for product in rows:
            if in_stock and product["stock"] <= 0:
                continue
            if category and product["category"] != category:
                continue
            if max_price is not None and product["price"] > max_price:
                continue
            if skin_type and skin_type not in product["attrs"].get("适用肤质", []):
                continue
            text = (
                f"{product['title']} {product['brand']} "
                f"{product['description']} {product['attrs']}"
            )
            if tokens and not any(token in text for token in tokens):
                continue
            matched.append(product)

        sorters = {
            "new": lambda item: item["id"],
            "price_asc": lambda item: item["price"],
            "price_desc": lambda item: item["price"],
            "popular": lambda item: item["stock"],
        }
        key = sorters.get(sort, sorters["new"])
        matched.sort(key=key, reverse=sort != "price_asc")

        total = len(matched)
        start = max(page - 1, 0) * page_size
        return matched[start : start + page_size], total

    async def categories(self) -> list[dict[str, Any]]:
        if self._session is None:
            counts: dict[str, int] = {}
            for product in DEMO_PRODUCTS:
                counts[product["category"]] = counts.get(product["category"], 0) + 1
            return [
                {"name": name, "count": count}
                for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
            ]

        rows = await self._session.execute(
            select(ProductRecord.category, func.count(ProductRecord.id))
            .group_by(ProductRecord.category)
            .order_by(func.count(ProductRecord.id).desc())
        )
        return [
            {"name": name, "count": int(count)} for name, count in rows.all()
        ]

    async def _rows(
        self,
        *,
        category: str | None = None,
        max_price: float | None = None,
    ) -> list[dict[str, Any]]:
        if self._session is None:
            return [dict(product) for product in DEMO_PRODUCTS]

        stmt = select(ProductRecord)
        if category:
            stmt = stmt.where(ProductRecord.category == category)
        if max_price is not None:
            stmt = stmt.where(ProductRecord.price <= max_price)
        result = await self._session.scalars(stmt.limit(200))
        return [_to_dict(row) for row in result.all()]

    async def get(self, product_id: str) -> dict[str, Any] | None:
        if self._session is None:
            return next(
                (dict(product) for product in DEMO_PRODUCTS if product["id"] == product_id),
                None,
            )
        row = await self._session.get(ProductRecord, product_id)
        return _to_dict(row) if row is not None else None


__all__ = ["CatalogRepository"]
