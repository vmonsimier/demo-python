from typing import Protocol

from base.base_repository import BaseRepository
from business.webhook.webhook_entity import WebhookEntity


class WebhookRepository(BaseRepository[WebhookEntity], Protocol):
    """Interface : stockage des webhooks reçus"""

    def get_by_external_id(self, external_id: str) -> WebhookEntity | None:
        raise NotImplementedError
