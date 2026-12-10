from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import demo_session
from app.demo.models import Customer, Fixture, Order, OrderItem, Product
from app.demo.schemas import ItemResponse, OrderResponse, ProductResponse, SummaryResponse

router = APIRouter(prefix="/api/demo", tags=["Synthetic shop"])
Database = Annotated[Session, Depends(demo_session)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=1000)]


@router.get("/summary", response_model=SummaryResponse)
def summary(session: Database) -> SummaryResponse:
    counts = {
        model.__tablename__: session.scalar(select(func.count()).select_from(model)) or 0
        for model in (Product, Customer, Order, OrderItem)
    }
    fixture = session.get(Fixture, 1)
    return SummaryResponse(fixture_version=fixture.version if fixture else None, **counts)


@router.get("/products", response_model=list[ProductResponse])
def products(session: Database, limit: Limit = 20, offset: Offset = 0):
    return session.scalars(select(Product).order_by(Product.id).limit(limit).offset(offset)).all()


def order_response(order: Order) -> OrderResponse:
    return OrderResponse(
        id=order.id,
        customer=order.customer.name,
        created_at=order.created_at,
        status=order.status,
        items=[
            ItemResponse(
                product=item.product.name,
                quantity=item.quantity,
                unit_price_cents=item.unit_price_cents,
            )
            for item in sorted(order.items, key=lambda item: item.id)
        ],
        total_cents=sum(item.quantity * item.unit_price_cents for item in order.items),
    )


def orders_query():
    return select(Order).options(
        selectinload(Order.customer),
        selectinload(Order.items).selectinload(OrderItem.product),
    )


@router.get("/orders", response_model=list[OrderResponse])
def orders(session: Database, limit: Limit = 20, offset: Offset = 0) -> list[OrderResponse]:
    return [
        order_response(order)
        for order in session.scalars(
            orders_query().order_by(Order.id).limit(limit).offset(offset)
        ).all()
    ]


@router.get("/orders/{order_id}", response_model=OrderResponse)
def order_detail(session: Database, order_id: Annotated[int, Path(ge=1, le=2147483647)]):
    order = session.scalar(orders_query().where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order_response(order)
