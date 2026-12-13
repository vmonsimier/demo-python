"""OrderMapper : entité <-> lignes des tables orders et order_lines."""

from decimal import Decimal
from uuid import UUID

from business.order.order_entity import OrderEntity, OrderLine, OrderStatus
from business.order.order_mapper import OrderMapper

ORDER_ID = UUID("8f14e45f-ceea-4e5a-9b1c-3d2f6a7b8c9d")


def line(product_id: str, quantity: int, unit_price: str) -> OrderLine:
    return OrderLine(product_id=product_id, quantity=quantity, unit_price=Decimal(unit_price))


def test_to_record_matches_the_tables() -> None:
    order = OrderEntity(id=ORDER_ID, lines=[line("BOOK", 2, "10.00"), line("PEN", 3, "0.50")])

    assert OrderMapper().to_record(order) == {
        "order": {"id": ORDER_ID, "status": "DRAFT"},
        "lines": [
            {
                "order_id": ORDER_ID,
                "position": 1,
                "product_id": "BOOK",
                "quantity": 2,
                "unit_price": Decimal("10.00"),
            },
            {
                "order_id": ORDER_ID,
                "position": 2,
                "product_id": "PEN",
                "quantity": 3,
                "unit_price": Decimal("0.50"),
            },
        ],
    }


def test_round_trip_keeps_the_order_intact() -> None:
    mapper = OrderMapper()
    order = OrderEntity(
        id=ORDER_ID,
        lines=[line("BOOK", 2, "10.00"), line("PEN", 3, "0.50")],
        status=OrderStatus.SENT,
    )

    rebuilt = mapper.to_entity(mapper.to_record(order))

    assert rebuilt.id == ORDER_ID
    assert rebuilt.status is OrderStatus.SENT
    assert rebuilt.lines == order.lines
    assert rebuilt.total == Decimal("21.50")
