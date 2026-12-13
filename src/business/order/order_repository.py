from typing import Protocol

from base.base_repository import BaseRepository
from business.order.order_entity import OrderEntity


class OrderRepository(BaseRepository[OrderEntity], Protocol):
    """Interface : stockage des commandes"""

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        raise NotImplementedError

    def list_unconfirmed(self) -> list[OrderEntity]:
        """Commandes pas encore confirmées par l'ERP."""
        raise NotImplementedError
