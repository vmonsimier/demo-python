from copy import deepcopy
from uuid import UUID

from business.order.order_entity import OrderEntity, SyncStatus


class InMemoryOrderRepository:
    """Stockage des commandes en mémoire : pour la démo et les tests.

    On stocke des copies, comme le ferait une vraie base : modifier un objet
    après add() ou update() ne modifie pas ce qui est stocké.
    """

    def __init__(self) -> None:
        self._orders: dict[UUID, OrderEntity] = {}

    def add(self, entity: OrderEntity) -> None:
        if entity.id in self._orders:
            raise ValueError(f"Commande {entity.id} déjà présente")
        self._orders[entity.id] = deepcopy(entity)

    def update(self, entity: OrderEntity) -> None:
        if entity.id not in self._orders:
            raise ValueError(f"Commande {entity.id} inconnue")
        self._orders[entity.id] = deepcopy(entity)

    def get(self, entity_id: UUID) -> OrderEntity | None:
        order = self._orders.get(entity_id)
        return deepcopy(order) if order else None

    def get_all(self) -> list[OrderEntity]:
        return [deepcopy(order) for order in self._orders.values()]

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        for order in self._orders.values():
            if order.external_id == external_id:
                return deepcopy(order)
        return None

    def list_unconfirmed(self) -> list[OrderEntity]:
        return [
            deepcopy(order)
            for order in self._orders.values()
            if order.status is not SyncStatus.CONFIRMED_BY_ERP
        ]
