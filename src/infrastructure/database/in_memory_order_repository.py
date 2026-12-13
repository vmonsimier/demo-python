from copy import deepcopy
from uuid import UUID

from business.order.order_entity import OrderEntity


class InMemoryOrderRepository:
    """Stockage des commandes en mémoire : pour la démo et les tests.

    On stocke des copies, comme le ferait une vraie base : modifier un objet
    après save() ne modifie pas ce qui est stocké.
    """

    def __init__(self) -> None:
        self._orders: dict[UUID, OrderEntity] = {}
        self._webhooks: dict[str, str] = {}

    def save(self, entity: OrderEntity) -> None:
        self._orders[entity.id] = deepcopy(entity)

    def get(self, entity_id: UUID) -> OrderEntity | None:
        order = self._orders.get(entity_id)
        return deepcopy(order) if order else None

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        for order in self._orders.values():
            if order.external_id == external_id:
                return deepcopy(order)
        return None

    def register_webhook(self, webhook_id: str, payload: str) -> bool:
        if webhook_id in self._webhooks:
            return False
        self._webhooks[webhook_id] = payload
        return True

    def list_unconfirmed(self) -> list[OrderEntity]:
        return [deepcopy(order) for order in self._orders.values() if order.reserves_stock]
