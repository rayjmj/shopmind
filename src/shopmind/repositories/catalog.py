"""商品检索：结构化过滤 + 关键词匹配；生产环境可替换为 Milvus 向量召回。"""

from typing import Any

from sqlalchemy import select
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
        if self._session is None:
            rows = [dict(product) for product in DEMO_PRODUCTS]
        else:
            stmt = select(ProductRecord).where(ProductRecord.stock > 0)
            if category:
                stmt = stmt.where(ProductRecord.category == category)
            if max_price is not None:
                stmt = stmt.where(ProductRecord.price <= max_price)
            result = await self._session.scalars(stmt.limit(100))
            rows = [_to_dict(row) for row in result.all()]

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

    async def get(self, product_id: str) -> dict[str, Any] | None:
        if self._session is None:
            return next(
                (dict(product) for product in DEMO_PRODUCTS if product["id"] == product_id),
                None,
            )
        row = await self._session.get(ProductRecord, product_id)
        return _to_dict(row) if row is not None else None


__all__ = ["CatalogRepository"]
