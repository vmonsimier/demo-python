"""Cas d'usage OrderService, avec le repository en mémoire et de faux ERP."""

from datetime import UTC, datetime

import pytest

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus
from business.order.order_service import OrderService, ReceiveOutcome
from infrastructure.in_memory.in_memory_order_repository import InMemoryOrderRepository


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
        updated_at=datetime(2026, 12, day, tzinfo=UTC),
        lines=[OrderLine(product_ref="GIEN-01", quantity=2)],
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
    outcome = service.receive(make_order())

    assert outcome is ReceiveOutcome.SENT_TO_ERP
    assert len(erp.sent) == 1
    saved = repository.get_by_external_id("1001")
    assert saved is not None
    assert saved.status is SyncStatus.SENT_TO_ERP


def test_older_version_never_replaces_a_newer_one(
    service: OrderService, repository: InMemoryOrderRepository, erp: FakeErpGateway
) -> None:
    service.receive(make_order(day=5))

    outcome = service.receive(make_order(day=2))  # arrivé en retard

    assert outcome is ReceiveOutcome.OUTDATED
    assert len(erp.sent) == 1
    saved = repository.get_by_external_id("1001")
    assert saved is not None
    assert saved.updated_at.day == 5


def test_newer_version_updates_the_same_order(
    service: OrderService, repository: InMemoryOrderRepository
) -> None:
    service.receive(make_order(day=1))
    first = repository.get_by_external_id("1001")

    outcome = service.receive(make_order(day=3))

    assert outcome is ReceiveOutcome.SENT_TO_ERP
    updated = repository.get_by_external_id("1001")
    assert first is not None and updated is not None
    assert updated.id == first.id  # pas de doublon de commande
    assert updated.updated_at.day == 3


def test_erp_error_marks_the_order_failed_with_the_reason(
    repository: InMemoryOrderRepository,
) -> None:
    service = OrderService(repository, BrokenErpGateway())

    outcome = service.receive(make_order())

    assert outcome is ReceiveOutcome.FAILED
    saved = repository.get_by_external_id("1001")
    assert saved is not None  # la commande n'est pas perdue
    assert saved.status is SyncStatus.FAILED
    assert saved.error == "AS/400 injoignable"


class LateRepository(InMemoryOrderRepository):
    """Simule deux livraisons simultanées du même webhook : la première lecture ne voit pas
    encore la commande, que l'autre requête enregistre juste avant notre add()."""

    def __init__(self, concurrent: OrderEntity) -> None:
        super().__init__()
        self.concurrent: OrderEntity | None = concurrent

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        if self.concurrent is not None:
            self.add(self.concurrent)
            self.concurrent = None
            return None
        return super().get_by_external_id(external_id)


def test_simultaneous_delivery_sends_the_pending_order(erp: FakeErpGateway) -> None:
    repository = LateRepository(concurrent=make_order(day=1))
    service = OrderService(repository, erp)

    outcome = service.receive(make_order(day=1))

    # Même version, encore PENDING : on ne sait pas si l'autre requête ira au bout, on envoie.
    # Envoi « au moins une fois » : c'est à l'ERP d'ignorer une référence déjà reçue.
    assert outcome is ReceiveOutcome.SENT_TO_ERP
    assert len(erp.sent) == 1
    assert len(repository.get_all()) == 1  # toujours une seule commande chez nous


def test_same_version_already_sent_is_outdated(service: OrderService, erp: FakeErpGateway) -> None:
    service.receive(make_order(day=1))

    outcome = service.receive(make_order(day=1))

    assert outcome is ReceiveOutcome.OUTDATED
    assert len(erp.sent) == 1


def test_pending_order_left_by_a_crash_is_sent_on_redelivery(
    repository: InMemoryOrderRepository, erp: FakeErpGateway
) -> None:
    repository.add(make_order(day=1))  # enregistrée, puis plantage avant l'appel à l'ERP
    service = OrderService(repository, erp)

    outcome = service.receive(make_order(day=1))  # Shopify renvoie le même webhook

    assert outcome is ReceiveOutcome.SENT_TO_ERP
    assert [order.external_id for order in erp.sent] == ["1001"]
    saved = repository.get_by_external_id("1001")
    assert saved is not None and saved.status is SyncStatus.SENT_TO_ERP
