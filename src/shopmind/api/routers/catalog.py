"""商品浏览路由：列表、详情、分类。"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from shopmind.api.deps import db_session
from shopmind.repositories.catalog import CatalogRepository
from shopmind.schemas import Category, Product, ProductList

router = APIRouter(tags=["catalog"])


@router.get("/products", response_model=ProductList)
async def list_products(
    session: Annotated[AsyncSession | None, Depends(db_session)],
    q: str = "",
    category: str | None = None,
    max_price: Annotated[float | None, Query(gt=0)] = None,
    skin_type: str | None = None,
    sort: Literal["new", "price_asc", "price_desc", "popular"] = "new",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=48)] = 12,
) -> ProductList:
    items, total = await CatalogRepository(session).browse(
        query=q,
        category=category,
        max_price=max_price,
        skin_type=skin_type,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return ProductList(
        items=[Product.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/products/{product_id}", response_model=Product)
async def get_product(
    product_id: str,
    session: Annotated[AsyncSession | None, Depends(db_session)],
) -> Product:
    product = await CatalogRepository(session).get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="商品不存在")
    return Product.model_validate(product)


@router.get("/categories", response_model=list[Category])
async def list_categories(
    session: Annotated[AsyncSession | None, Depends(db_session)],
) -> list[Category]:
    rows = await CatalogRepository(session).categories()
    return [Category.model_validate(row) for row in rows]
