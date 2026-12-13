from collections.abc import Iterable
from copy import deepcopy
from uuid import UUID

from business.exceptions import OrderAlreadyExists, OrderNotFound
from business.order.order_entity import OrderEntity, SyncStatus


class InMemoryOrderRepository:
    """Stockage des commandes en mémoire : pour la démo sans base et les tests.

    Même contrat que PostgresOrderRepository (mêmes erreurs, même tri), vérifié par
    tests/contract. On stocke des copies, comme une vraie base : modifier un objet
    après add() ou update() ne modifie pas ce qui est stocké.
    """

    def __init__(self) -> None:
        self._orders: dict[UUID, OrderEntity] = {}

    def add(self, entity: OrderEntity) -> None:
        if entity.id in self._orders or self._find(entity.external_id):
            raise OrderAlreadyExists(f"Commande {entity.external_id} déjà présente")
        self._orders[entity.id] = deepcopy(entity)

    def update(self, entity: OrderEntity) -> None:
        if entity.id not in self._orders:
            raise OrderNotFound(f"Commande {entity.id} inconnue")
        self._orders[entity.id] = deepcopy(entity)

    def get(self, entity_id: UUID) -> OrderEntity | None:
        order = self._orders.get(entity_id)
        return deepcopy(order) if order else None

    def get_all(self) -> list[OrderEntity]:
        return self._sorted(self._orders.values())

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        order = self._find(external_id)
        return deepcopy(order) if order else None

    def list_unconfirmed(self) -> list[OrderEntity]:
        return self._sorted(
            order
            for order in self._orders.values()
            if order.status is not SyncStatus.CONFIRMED_BY_ERP
        )

    def _find(self, external_id: str) -> OrderEntity | None:
        return next((o for o in self._orders.values() if o.external_id == external_id), None)

    @staticmethod
    def _sorted(orders: Iterable[OrderEntity]) -> list[OrderEntity]:
        """Même tri que Postgres : ORDER BY updated_at, external_id."""
        return [deepcopy(o) for o in sorted(orders, key=lambda o: (o.updated_at, o.external_id))]
