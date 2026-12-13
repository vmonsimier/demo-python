import logging
from typing import Any

from business.order.order_entity import OrderEntity
from infrastructure.talend.talend_order_mapper import TalendOrderMapper

logger = logging.getLogger(__name__)


class TalendOrderGateway:
    """Transmet la commande à l'AS/400 en la déposant dans une outbox que Talend vient lire.

    Démo : outbox en mémoire. En vrai : une table ou un dossier lu par le job Talend.
    """

    def __init__(self) -> None:
        self.mapper = TalendOrderMapper()
        self.outbox: list[dict[str, Any]] = []

    def send(self, order: OrderEntity) -> None:
        record = self.mapper.map(order)
        self.outbox.append(record)
        logger.info("Talend : commande déposée dans l'outbox %s", record)
