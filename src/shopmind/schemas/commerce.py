"""商城、订单、运营分析接口的数据契约。"""

from typing import Any

from pydantic import BaseModel, Field


class Product(BaseModel):
    id: str
    title: str
    brand: str
    category: str
    price: float
    stock: int
    attrs: dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    image_url: str | None = None


class ProductList(BaseModel):
    items: list[Product]
    total: int
    page: int
    page_size: int


class Category(BaseModel):
    name: str
    count: int


class OrderItem(BaseModel):
    product_id: str
    title: str | None = None
    quantity: int
    unit_price: float


class Shipment(BaseModel):
    carrier: str
    tracking_no: str
    status: str


class Order(BaseModel):
    id: str
    status: str
    total_amount: float
    created_at: str
    items: list[OrderItem] = Field(default_factory=list)
    shipment: Shipment | None = None


class AnalyticsSummary(BaseModel):
    days: int
    gmv: float
    orders: int
    avg_order_value: float


class CategoryGmv(BaseModel):
    category: str
    gmv: float


class RefundSummary(BaseModel):
    days: int
    refund_tickets: int
    orders: int
    refund_rate: float


class TrendPoint(BaseModel):
    date: str
    gmv: float


class AnalyticsOverview(BaseModel):
    summary: AnalyticsSummary
    categories: list[CategoryGmv]
    refunds: RefundSummary
    trend: list[TrendPoint]


class SupportHandoffRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)
    order_id: str | None = None
    product_id: str | None = None
    contact: str | None = Field(default=None, max_length=120)


class SupportHandoffResponse(BaseModel):
    ticket_id: str
    status: str
    queue_position: int
    message: str
