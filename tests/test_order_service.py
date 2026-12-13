"""Cas d'usage OrderService, avec le repository en mémoire et de faux ERP."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus
from business.order.order_service import OrderService, ReceiveOutcome
from infrastructure.database.in_memory_order_repository import InMemoryOrderRepository


class FakeErpGateway:
    """Faux ERP : retient ce qu'on lui envoie."""

    def __init__(self) -> None:
        self.sent: list[OrderEntity] = []

    def send(self, order: OrderEntity) -> None:
        self.sent.append(order)


class BrokenErpGateway:
    """Faux ERP en panne."""

    def send(self, order: OrderEntity) -> None:
        raise ConnectionError("AS/400 injoignable")


def make_order(day: int = 1) -> OrderEntity:
    return OrderEntity(
        external_id="1001",
        number="#1001",
        email="client@example.com",
        updated_at=datetime(2026, 12, day, tzinfo=UTC),
        lines=[OrderLine(sku="GIEN-01", quantity=2, unit_price=Decimal("42.00"))],
    )


@pytest.fixture
def repository() -> InMemoryOrderRepository:
    return InMemoryOrderRepository()


@pytest.fixture
def erp() -> FakeErpGateway:
    return FakeErpGateway()


@pytest.fixture
def service(repository: InMemoryOrderRepository, erp: FakeErpGateway) -> OrderService:
    return OrderService(repository, erp)


def test_new_order_is_saved_and_sent_to_erp(
    service: OrderService, repository: InMemoryOrderRepository, erp: FakeErpGateway
) -> None:
    outcome = service.receive(make_order(), "webhook-1", "{}")

    assert outcome is ReceiveOutcome.SENT_TO_ERP
    assert len(erp.sent) == 1
    saved = repository.get_by_external_id("1001")
    assert saved is not None
    assert saved.status is SyncStatus.SENT_TO_ERP


def test_same_webhook_twice_is_ignored(service: OrderService, erp: FakeErpGateway) -> None:
    service.receive(make_order(), "webhook-1", "{}")

    outcome = service.receive(make_order(), "webhook-1", "{}")

    assert outcome is ReceiveOutcome.DUPLICATE
    assert len(erp.sent) == 1


def test_older_version_never_replaces_a_newer_one(
    service: OrderService, repository: InMemoryOrderRepository, erp: FakeErpGateway
) -> None:
    service.receive(make_order(day=5), "webhook-1", "{}")

    outcome = service.receive(make_order(day=2), "webhook-2", "{}")  # arrivé en retard

    assert outcome is ReceiveOutcome.OUTDATED
    assert len(erp.sent) == 1
    saved = repository.get_by_external_id("1001")
    assert saved is not None
    assert saved.updated_at.day == 5


def test_newer_version_updates_the_same_order(
    service: OrderService, repository: InMemoryOrderRepository
) -> None:
    service.receive(make_order(day=1), "webhook-1", "{}")
    first = repository.get_by_external_id("1001")

    outcome = service.receive(make_order(day=3), "webhook-2", "{}")

    assert outcome is ReceiveOutcome.SENT_TO_ERP
    updated = repository.get_by_external_id("1001")
    assert first is not None and updated is not None
    assert updated.id == first.id  # pas de doublon de commande
    assert updated.updated_at.day == 3


def test_erp_error_marks_the_order_failed_with_the_reason(
    repository: InMemoryOrderRepository,
) -> None:
    service = OrderService(repository, BrokenErpGateway())

    outcome = service.receive(make_order(), "webhook-1", "{}")

    assert outcome is ReceiveOutcome.FAILED
    saved = repository.get_by_external_id("1001")
    assert saved is not None  # la commande n'est pas perdue
    assert saved.status is SyncStatus.FAILED
    assert saved.last_error == "AS/400 injoignable"
