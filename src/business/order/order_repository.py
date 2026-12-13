from typing import Protocol

from base.base_repository import BaseRepository
from business.order.order_entity import OrderEntity


class OrderRepository(BaseRepository[OrderEntity], Protocol):
    """Interface : stockage des commandes et des webhooks reçus.

    Implémentations : infrastructure/database/in_memory_order_repository.py (démo, tests)
    et infrastructure/database/postgres_order_repository.py.
    """

    def get_by_external_id(self, external_id: str) -> OrderEntity | None: ...

    def register_webhook(self, webhook_id: str, payload: str) -> bool:
        """Mémorise un webhook reçu. Renvoie False s'il avait déjà été reçu."""
        ...

    def list_unconfirmed(self) -> list[OrderEntity]:
        """Commandes pas encore confirmées par l'ERP."""
        ...
