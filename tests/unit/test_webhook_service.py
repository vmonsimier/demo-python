"""Cas d'usage WebhookService, avec le repository en mémoire."""

import pytest

from business.webhook.webhook_entity import WebhookEntity, WebhookStatus
from business.webhook.webhook_service import WebhookService
from infrastructure.in_memory.in_memory_webhook_repository import InMemoryWebhookRepository


@pytest.fixture
def repository() -> InMemoryWebhookRepository:
    return InMemoryWebhookRepository()


@pytest.fixture
def service(repository: InMemoryWebhookRepository) -> WebhookService:
    return WebhookService(repository)


def test_new_webhook_is_registered_as_received(
    service: WebhookService, repository: InMemoryWebhookRepository
) -> None:
    webhook = service.register("webhook-1", '{"id": 1001}')

    assert webhook is not None
    stored = repository.get_by_external_id("webhook-1")
    assert stored is not None
    assert stored.status is WebhookStatus.RECEIVED
    assert stored.payload == '{"id": 1001}'


def test_processed_webhook_delivered_again_is_a_duplicate(service: WebhookService) -> None:
    webhook = service.register("webhook-1", "{}")
    assert webhook is not None
    service.mark_processed(webhook)

    assert service.register("webhook-1", "{}") is None


def test_rejected_webhook_delivered_again_is_a_duplicate(service: WebhookService) -> None:
    webhook = service.register("webhook-1", "{}")
    assert webhook is not None
    service.mark_rejected(webhook, "illisible")

    assert service.register("webhook-1", "{}") is None


def test_interrupted_webhook_is_returned_to_be_processed_again(service: WebhookService) -> None:
    first = service.register("webhook-1", "{}")  # puis plantage : reste RECEIVED

    again = service.register("webhook-1", "{}")

    assert first is not None and again is not None
    assert again.id == first.id  # le même webhook, pas un second enregistrement


class RacingRepository(InMemoryWebhookRepository):
    """Simule une autre requête qui enregistre le même webhook juste avant notre add()."""

    def __init__(self) -> None:
        super().__init__()
        self.raced = False

    def get_by_external_id(self, external_id: str) -> WebhookEntity | None:
        if not self.raced:
            self.raced = True
            super().add(WebhookEntity(external_id=external_id, payload="{}"))
            return None  # notre lecture a eu lieu avant l'ajout de l'autre requête
        return super().get_by_external_id(external_id)


def test_simultaneous_delivery_does_not_fail() -> None:
    repository = RacingRepository()

    webhook = WebhookService(repository).register("webhook-1", "{}")

    assert webhook is not None  # encore RECEIVED : la règle de version des commandes tranchera
    assert len(repository.get_all()) == 1


def test_mark_rejected_keeps_the_reason(
    service: WebhookService, repository: InMemoryWebhookRepository
) -> None:
    webhook = service.register("webhook-1", "{}")
    assert webhook is not None

    service.mark_rejected(webhook, "Ligne sans sku")

    stored = repository.get(webhook.id)
    assert stored is not None
    assert stored.status is WebhookStatus.REJECTED
    assert stored.error == "Ligne sans sku"
