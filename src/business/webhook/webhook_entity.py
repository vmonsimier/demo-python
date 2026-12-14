from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from base.base_entity import BaseEntity
from business.exceptions import InvalidTransition


class WebhookStatus(StrEnum):
    """Où en est le traitement d'un webhook reçu."""

    RECEIVED = "RECEIVED"  # enregistré, pas encore traité (ou traitement interrompu)
    PROCESSED = "PROCESSED"  # traité : la commande a été transmise au service
    REJECTED = "REJECTED"  # illisible : gardé avec la raison, pour être corrigé et rejoué


# Pour chaque statut : ceux vers lesquels on a le droit d'aller.
ALLOWED_TRANSITIONS: dict[WebhookStatus, set[WebhookStatus]] = {
    WebhookStatus.RECEIVED: {WebhookStatus.PROCESSED, WebhookStatus.REJECTED},
    WebhookStatus.PROCESSED: set(),
    WebhookStatus.REJECTED: {WebhookStatus.RECEIVED},  # rejeu après correction
}


@dataclass(eq=False, kw_only=True)
class WebhookEntity(BaseEntity):
    """Un webhook reçu du site, tel quel, et où en est son traitement."""

    external_id: str  # identifiant de livraison donné par le site : sert au dédoublonnage
    payload: str  # corps brut, non modifié : permet de rejouer
    received_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    status: WebhookStatus = WebhookStatus.RECEIVED
    error: str | None = None  # raison du rejet

    @property
    def is_handled(self) -> bool:
        """Traité ou rejeté : une nouvelle livraison du même webhook est un doublon."""
        return self.status is not WebhookStatus.RECEIVED

    def change_status(self, new_status: WebhookStatus, error: str | None = None) -> None:
        if new_status not in ALLOWED_TRANSITIONS[self.status]:
            raise InvalidTransition(f"{self.status} -> {new_status} interdit")
        self.status = new_status
        self.error = error
