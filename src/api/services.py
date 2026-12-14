"""Les services de l'application, regroupés dans un seul objet.

create_app reçoit un Services (les tests le fabriquent avec leurs propres implémentations)
ou le construit lui-même. Ajouter un service = ajouter un champ ici, pas un paramètre partout.
"""

from dataclasses import dataclass

from business.order.order_service import OrderService
from business.webhook.webhook_service import WebhookService


@dataclass(frozen=True)
class Services:
    order: OrderService
    webhook: WebhookService
