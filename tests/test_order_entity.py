"""Transitions de statut portées par l'entité."""

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from business.order.order_entity import InvalidTransition, OrderEntity, OrderLine, SyncStatus


def make_order() -> OrderEntity:
    return OrderEntity(
        external_id="1001",
        number="#1001",
        email="client@example.com",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        lines=[OrderLine(sku="GIEN-01", quantity=2, unit_price=Decimal("42.00"))],
    )


def test_new_order_is_pending() -> None:
    assert make_order().status is SyncStatus.PENDING


def test_happy_path_sent_then_confirmed() -> None:
    order = make_order()

    order.mark_sent_to_erp()
    order.mark_confirmed("AS400-778")

    assert order.status is SyncStatus.CONFIRMED_BY_ERP
    assert order.erp_order_number == "AS400-778"
    assert order.attempts == 1


def test_failed_order_keeps_the_reason() -> None:
    order = make_order()

    order.mark_failed("ERP injoignable")

    assert order.status is SyncStatus.FAILED
    assert order.last_error == "ERP injoignable"


def test_failed_order_can_be_retried() -> None:
    order = make_order()
    order.mark_failed("ERP injoignable")

    order.retry()

    assert order.status is SyncStatus.PENDING


def confirmed_order() -> OrderEntity:
    order = make_order()
    order.mark_sent_to_erp()
    order.mark_confirmed("AS400-778")
    return order


@pytest.mark.parametrize(
    ("build", "transition"),
    [
        (make_order, lambda o: o.mark_confirmed("X")),  # PENDING -> CONFIRMED : saute l'envoi
        (make_order, lambda o: o.retry()),  # PENDING -> PENDING : rien à rejouer
        (confirmed_order, lambda o: o.mark_failed("trop tard")),  # CONFIRMED est final
        (confirmed_order, lambda o: o.mark_sent_to_erp()),
    ],
)
def test_forbidden_transitions_raise(
    build: Callable[[], OrderEntity], transition: Callable[[OrderEntity], None]
) -> None:
    order = build()
    status_before = order.status

    with pytest.raises(InvalidTransition):
        transition(order)
    assert order.status is status_before
