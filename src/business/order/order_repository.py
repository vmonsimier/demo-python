from abc import ABC

from base.base_repository import BaseRepository
from business.order.order_entity import OrderEntity


class OrderRepository(BaseRepository[OrderEntity], ABC):
    """Interface du stockage des commandes : add(order) et get(order_id).

    Implémentations : infrastructure.memory_order_repository (tests)
    et infrastructure.postgres_order_repository (application).
    """
