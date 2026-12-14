"""Transitions de statut portées par l'entité."""

from datetime import UTC, datetime

import pytest

from business.exceptions import InvalidTransition
from business.order.order_entity import OrderEntity, OrderLine, SyncStatus


def make_order(status: SyncStatus = SyncStatus.PENDING) -> OrderEntity:
    return OrderEntity(
        external_id="1001",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        lines=[OrderLine(product_ref="GIEN-01", quantity=2)],
        status=status,
    )


def test_new_order_is_pending() -> None:
    assert make_order().status is SyncStatus.PENDING


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (SyncStatus.PENDING, SyncStatus.SENT_TO_ERP),
        (SyncStatus.PENDING, SyncStatus.FAILED),
        (SyncStatus.SENT_TO_ERP, SyncStatus.CONFIRMED_BY_ERP),
        (SyncStatus.SENT_TO_ERP, SyncStatus.FAILED),
        (SyncStatus.FAILED, SyncStatus.PENDING),  # on rejoue une commande en erreur
    ],
)
def test_allowed_transitions(start: SyncStatus, end: SyncStatus) -> None:
    order = make_order(start)

    order.change_status(end)

    assert order.status is end


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (SyncStatus.PENDING, SyncStatus.CONFIRMED_BY_ERP),  # confirmée sans avoir été envoyée
        (SyncStatus.FAILED, SyncStatus.SENT_TO_ERP),  # il faut repasser par PENDING
        (SyncStatus.CONFIRMED_BY_ERP, SyncStatus.FAILED),  # CONFIRMED est final
    ],
)
def test_forbidden_transitions_raise(start: SyncStatus, end: SyncStatus) -> None:
    order = make_order(start)

    with pytest.raises(InvalidTransition):
        order.change_status(end)
    assert order.status is start


def test_failure_keeps_the_reason() -> None:
    order = make_order()

    order.change_status(SyncStatus.FAILED, error="ERP injoignable")

    assert order.error == "ERP injoignable"
