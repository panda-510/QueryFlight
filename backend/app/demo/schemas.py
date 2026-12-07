from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category: str
    price_cents: int


class ItemResponse(BaseModel):
    product: str
    quantity: int
    unit_price_cents: int


class OrderResponse(BaseModel):
    id: int
    customer: str
    created_at: datetime
    status: Literal["pending", "shipped", "delivered"]
    items: list[ItemResponse]
    total_cents: int


class SummaryResponse(BaseModel):
    fixture_version: str | None
    products: int
    customers: int
    orders: int
    order_items: int
    currency: Literal["USD"] = "USD"
