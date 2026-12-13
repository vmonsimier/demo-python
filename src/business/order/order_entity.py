from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from base.base_entity import BaseEntity


class SyncStatus(StrEnum):
    """Où en est la commande dans sa transmission à l'ERP."""

    PENDING = "PENDING"
    SENT_TO_ERP = "SENT_TO_ERP"
    CONFIRMED_BY_ERP = "CONFIRMED_BY_ERP"
    FAILED = "FAILED"


# Pour chaque statut : ceux vers lesquels on a le droit d'aller.
ALLOWED_TRANSITIONS: dict[SyncStatus, set[SyncStatus]] = {
    SyncStatus.PENDING: {SyncStatus.SENT_TO_ERP, SyncStatus.FAILED},
    SyncStatus.SENT_TO_ERP: {SyncStatus.CONFIRMED_BY_ERP, SyncStatus.FAILED},
    SyncStatus.FAILED: {SyncStatus.PENDING},
    SyncStatus.CONFIRMED_BY_ERP: set(),
}


class InvalidTransition(Exception):
    """Changement de statut interdit."""


@dataclass(frozen=True)
class OrderLine:
    """Un article commandé et sa quantité."""

    product_ref: str
    quantity: int


@dataclass(eq=False, kw_only=True)
class OrderEntity(BaseEntity):
    """Une commande reçue du site, et où elle en est avec l'ERP."""

    external_id: str  # identifiant sur le site : sert à reconnaître la commande
    updated_at: datetime  # version : sert à ignorer une version plus ancienne
    lines: list[OrderLine]
    status: SyncStatus = SyncStatus.PENDING
    error: str | None = None  # raison du dernier échec

    def change_status(self, new_status: SyncStatus, error: str | None = None) -> None:
        if new_status not in ALLOWED_TRANSITIONS[self.status]:
            raise InvalidTransition(f"{self.status} -> {new_status} interdit")
        self.status = new_status
        self.error = error
