from dataclasses import replace
from enum import StrEnum

from base.base_service import BaseService
from business.order.erp_order_gateway import ErpOrderGateway
from business.order.order_entity import OrderEntity, SyncStatus
from business.order.order_repository import OrderRepository
from shared.exceptions import OrderAlreadyExists


class ReceiveOutcome(StrEnum):
    """Ce que le service a fait d'une commande reçue."""

    OUTDATED = "OUTDATED"  # version plus ancienne, ou identique et déjà transmise : ignorée
    SENT_TO_ERP = "SENT_TO_ERP"
    FAILED = "FAILED"  # enregistrée, mais l'ERP a refusé : à rejouer


class OrderService(BaseService):
    """Cas d'usage : recevoir une commande, l'enregistrer, la transmettre à l'ERP."""

    def __init__(self, repository: OrderRepository, erp_order_gateway: ErpOrderGateway) -> None:
        self.repository = repository
        self.erp_order_gateway = erp_order_gateway

    def receive(self, order: OrderEntity) -> ReceiveOutcome:
        # On enregistre AVANT d'appeler l'ERP : si l'ERP échoue, la commande n'est pas perdue.
        known = self.repository.get_by_external_id(order.external_id)
        if known is None:
            try:
                self.repository.add(order)
            except OrderAlreadyExists:
                # Même webhook livré deux fois en même temps : l'autre requête l'a enregistrée
                # entre notre lecture et notre ajout : on la relit, puis règle de version.
                known = self.repository.get_by_external_id(order.external_id)
                if known is None:
                    raise
        if known is not None:
            if order.updated_at < known.updated_at: # Attention format datetime/changements d'heures
                return ReceiveOutcome.OUTDATED
            if order.updated_at == known.updated_at:
                if known.status is not SyncStatus.PENDING:
                    return ReceiveOutcome.OUTDATED  # même version, déjà transmise (ou en échec)
                # Même version, jamais transmise : le traitement précédent a été interrompu
                # (plantage) ou est encore en cours (livraison simultanée). On renvoie :
                # envoi « au moins une fois », c'est à l'ERP d'ignorer une référence déjà reçue.
                order = known
            else:
                # Même commande, version plus récente : nouvel objet avec l'identifiant connu
                # (on ne modifie pas l'id d'un objet existant, son hash en dépend).
                order = replace(order, id=known.id)
                self.repository.update(order)

        try:
            self.erp_order_gateway.send(order)
        except Exception as error:  # toute erreur du connecteur : on garde la raison
            order.change_status(SyncStatus.FAILED, error=str(error))
            outcome = ReceiveOutcome.FAILED
        else:
            order.change_status(SyncStatus.SENT_TO_ERP)
            outcome = ReceiveOutcome.SENT_TO_ERP
        self.repository.update(order)
        return outcome
