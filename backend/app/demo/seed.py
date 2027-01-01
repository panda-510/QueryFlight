from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, func, select, text
from sqlalchemy.orm import Session

from app.demo.models import Customer, DemoBase, Fixture, Order, OrderItem, PlanProduct, Product

FIXTURE_VERSION = "shop-v1"
PRODUCT_NAMES = (
    "Canvas backpack",
    "Desk lamp",
    "Ceramic mug",
    "Notebook set",
    "Wireless mouse",
    "Cotton tote",
    "Water bottle",
    "Desk mat",
    "USB-C cable",
    "Pen set",
    "Laptop stand",
    "Travel pouch",
)


def initialize_demo(engine: Engine) -> None:
    """Atomic fixed fixture; never replace an existing dataset or accept caller data."""
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(51001)"))
        DemoBase.metadata.create_all(connection)
        with Session(bind=connection) as session:
            fixture = session.get(Fixture, 1)
            if fixture:
                if fixture.version != FIXTURE_VERSION:
                    raise RuntimeError("Unsupported fixture version; use a fresh demo database.")
                if not session.scalar(select(func.count()).select_from(PlanProduct)):
                    session.add_all(
                        PlanProduct(
                            id=i,
                            category=("Workspace", "Everyday", "Travel")[(i - 1) % 3],
                            price_cents=900 + i * 250,
                        )
                        for i in range(1, 501)
                    )
                    session.flush()
                return
            for model in (Customer, Product, Order, OrderItem):
                if session.scalar(select(func.count()).select_from(model)):
                    raise RuntimeError("Refusing to seed a nonempty, unrecognized demo database.")
            products = [
                Product(
                    id=i,
                    name=name,
                    category=("Workspace", "Everyday", "Travel")[(i - 1) % 3],
                    price_cents=900 + i * 250,
                )
                for i, name in enumerate(PRODUCT_NAMES, start=1)
            ]
            session.add_all(products)
            session.add_all(
                [
                    PlanProduct(
                        id=i,
                        category=("Workspace", "Everyday", "Travel")[(i - 1) % 3],
                        price_cents=900 + i * 250,
                    )
                    for i in range(1, 501)
                ]
            )
            session.add_all(
                [
                    Customer(id=i, name=f"Demo customer {i:02}", email=f"customer{i}@example.test")
                    for i in range(1, 9)
                ]
            )
            session.flush()
            for i in range(1, 17):
                order = Order(
                    id=i,
                    customer_id=(i - 1) % 8 + 1,
                    created_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=i - 1),
                    status=("pending", "shipped", "delivered")[(i - 1) % 3],
                )
                session.add(order)
                session.flush()
                for j in range(2):
                    product = products[(i + j - 1) % len(products)]
                    session.add(
                        OrderItem(
                            id=(i - 1) * 2 + j + 1,
                            order_id=i,
                            product_id=product.id,
                            quantity=j + 1,
                            unit_price_cents=product.price_cents,
                        )
                    )
            session.add(Fixture(id=1, version=FIXTURE_VERSION))
            session.flush()
