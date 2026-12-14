from collections.abc import Iterable
from copy import deepcopy
from uuid import UUID

from business.exceptions import WebhookAlreadyExists, WebhookNotFound
from business.webhook.webhook_entity import WebhookEntity


class InMemoryWebhookRepository:
    """Stockage des webhooks en mémoire : pour la démo sans base et les tests.

    Même contrat que PostgresWebhookRepository (mêmes erreurs, même tri), vérifié par
    tests/contract. On stocke des copies, comme une vraie base.
    """

    def __init__(self) -> None:
        self._webhooks: dict[UUID, WebhookEntity] = {}

    def add(self, entity: WebhookEntity) -> None:
        if entity.id in self._webhooks or self._find(entity.external_id):
            raise WebhookAlreadyExists(f"Webhook {entity.external_id} déjà présent")
        self._webhooks[entity.id] = deepcopy(entity)

    def update(self, entity: WebhookEntity) -> None:
        if entity.id not in self._webhooks:
            raise WebhookNotFound(f"Webhook {entity.id} inconnu")
        self._webhooks[entity.id] = deepcopy(entity)

    def get(self, entity_id: UUID) -> WebhookEntity | None:
        webhook = self._webhooks.get(entity_id)
        return deepcopy(webhook) if webhook else None

    def get_all(self) -> list[WebhookEntity]:
        return self._sorted(self._webhooks.values())

    def get_by_external_id(self, external_id: str) -> WebhookEntity | None:
        webhook = self._find(external_id)
        return deepcopy(webhook) if webhook else None

    def _find(self, external_id: str) -> WebhookEntity | None:
        return next((w for w in self._webhooks.values() if w.external_id == external_id), None)

    @staticmethod
    def _sorted(webhooks: Iterable[WebhookEntity]) -> list[WebhookEntity]:
        """Même tri que Postgres : ORDER BY received_at, external_id."""
        return [deepcopy(w) for w in sorted(webhooks, key=lambda w: (w.received_at, w.external_id))]
