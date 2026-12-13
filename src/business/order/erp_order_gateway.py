from typing import Protocol

from base.base_gateway import BaseGateway
from business.order.order_entity import OrderEntity


class ErpOrderGateway(BaseGateway, Protocol):
    """Interface : transmettre une commande à l'ERP (AS/400 via Talend, Business Central...)."""

    def send(self, order: OrderEntity) -> None:
        """Transmet la commande. Lève une exception si l'envoi échoue."""
        raise NotImplementedError
