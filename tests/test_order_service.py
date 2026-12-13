"""Cas d'usage et règles métier, avec le repository en mémoire."""

from decimal import Decimal
from uuid import uuid4

import pytest

from business.order.order_entity import (
    InvalidOrder,
    OrderAlreadySent,
    OrderEntity,
    OrderLine,
    OrderStatus,
)
from business.order.order_service import OrderNotFound, OrderService
from infrastructure.memory_order_repository import MemoryOrderRepository


def line(product_id: str = "BOOK", quantity: int = 1, unit_price: str = "10.00") -> OrderLine:
    return OrderLine(product_id=product_id, quantity=quantity, unit_price=Decimal(unit_price))


@pytest.fixture
def repository() -> MemoryOrderRepository:
    return MemoryOrderRepository()


@pytest.fixture
def service(repository: MemoryOrderRepository) -> OrderService:
    return OrderService(repository)


# --- Cas d'usage ---


def test_create_order_saves_the_order(
    service: OrderService, repository: MemoryOrderRepository
) -> None:
    order = service.create_order([line()])

    saved = repository.get(order.id)
    assert saved is not None
    assert saved.id == order.id


def test_created_order_is_draft(service: OrderService) -> None:
    assert service.create_order([line()]).status is OrderStatus.DRAFT


def test_create_order_without_lines_is_rejected(service: OrderService) -> None:
    with pytest.raises(InvalidOrder):
        service.create_order([])


def test_get_order_returns_the_saved_order(service: OrderService) -> None:
    order = service.create_order([line("BOOK", 2, "10.00")])

    found = service.get_order(order.id)

    assert found.id == order.id
    assert found.lines == order.lines


def test_get_unknown_order_raises(service: OrderService) -> None:
    with pytest.raises(OrderNotFound):
        service.get_order(uuid4())


# --- Règles portées par l'entité ---


@pytest.mark.parametrize("quantity", [0, -1])
def test_quantity_must_be_strictly_positive(quantity: int) -> None:
    with pytest.raises(InvalidOrder):
        line(quantity=quantity)


def test_order_needs_at_least_one_line() -> None:
    with pytest.raises(InvalidOrder):
        OrderEntity(lines=[])


def test_total_is_the_sum_of_lines() -> None:
    order = OrderEntity(lines=[line("BOOK", 2, "10.00"), line("PEN", 3, "0.50")])

    assert order.total == Decimal("21.50")


def test_adding_a_line_to_a_draft_updates_the_total() -> None:
    order = OrderEntity(lines=[line("BOOK", 1, "10.00")])

    order.add_line(line("PEN", 2, "0.50"))

    assert order.total == Decimal("11.00")


def test_send_marks_the_order_as_sent() -> None:
    order = OrderEntity(lines=[line()])

    order.send()

    assert order.status is OrderStatus.SENT


def test_sent_order_cannot_receive_new_lines() -> None:
    first = line("BOOK")
    order = OrderEntity(lines=[first])
    order.send()

    with pytest.raises(OrderAlreadySent):
        order.add_line(line("PEN"))
    assert order.lines == [first]


def test_sent_order_cannot_be_sent_again() -> None:
    order = OrderEntity(lines=[line()])
    order.send()

    with pytest.raises(OrderAlreadySent):
        order.send()
