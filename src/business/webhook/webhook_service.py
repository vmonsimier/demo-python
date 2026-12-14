from base.base_service import BaseService
from business.exceptions import WebhookAlreadyExists
from business.webhook.webhook_entity import WebhookEntity, WebhookStatus
from business.webhook.webhook_repository import WebhookRepository


class WebhookService(BaseService):
    """Cas d'usage : garder chaque webhook reçu et ne traiter chacun qu'une fois.

    Un site e-commerce livre ses webhooks « au moins une fois » : le même peut arriver
    plusieurs fois, toujours avec le même identifiant de livraison (external_id).
    """

    def __init__(self, repository: WebhookRepository) -> None:
        self.repository = repository

    def register(self, external_id: str, payload: str) -> WebhookEntity | None:
        """Enregistre le webhook AVANT son traitement. None : déjà traité ou rejeté (doublon).

        Déjà connu mais encore RECEIVED : le traitement précédent a été interrompu
        (plantage), on le renvoie pour qu'il soit traité à nouveau.
        """
        known = self.repository.get_by_external_id(external_id)
        if known is None:
            webhook = WebhookEntity(external_id=external_id, payload=payload)
            try:
                self.repository.add(webhook)
                return webhook
            except WebhookAlreadyExists:
                # Même webhook livré deux fois en même temps : l'autre requête l'a enregistré
                # entre notre lecture et notre ajout. Le service de commandes arrêtera
                # le second traitement (règle de version).
                known = self.repository.get_by_external_id(external_id)
                if known is None:
                    raise
        return None if known.is_handled else known

    def mark_processed(self, webhook: WebhookEntity) -> None:
        webhook.change_status(WebhookStatus.PROCESSED)
        self.repository.update(webhook)

    def mark_rejected(self, webhook: WebhookEntity, error: str) -> None:
        webhook.change_status(WebhookStatus.REJECTED, error=error)
        self.repository.update(webhook)
