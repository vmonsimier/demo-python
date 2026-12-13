from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from base.base_entity import BaseEntity


class SyncStatus(StrEnum):
    """Où en est la commande dans sa transmission à l'ERP."""

    PENDING = "PENDING"
    SENT_TO_ERP = "SENT_TO_ERP"
    CONFIRMED_BY_ERP = "CONFIRMED_BY_ERP"
    FAILED = "FAILED"


# Pour chaque statut : les statuts vers lesquels on a le droit d'aller.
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
    """Une ligne de commande : un article, une quantité, un prix unitaire."""

    sku: str
    quantity: int
    unit_price: Decimal


@dataclass(eq=False, kw_only=True)
class OrderEntity(BaseEntity):
    """Une commande reçue du site e-commerce, et son état de synchronisation avec l'ERP."""

    external_id: str  # identifiant de la commande sur le site e-commerce
    number: str  # numéro lisible, ex. "#1001"
    email: str
    updated_at: datetime  # date de version, fournie par le site
    lines: list[OrderLine]
    status: SyncStatus = SyncStatus.PENDING
    attempts: int = 0
    last_error: str | None = None
    erp_order_number: str | None = None

    @property
    def reserves_stock(self) -> bool:
        """Tant que l'ERP ne l'a pas confirmée, la commande n'est pas déduite de son stock."""
        return self.status is not SyncStatus.CONFIRMED_BY_ERP

    def mark_sent_to_erp(self) -> None:
        self._move_to(SyncStatus.SENT_TO_ERP)
        self.attempts += 1
        self.last_error = None

    def mark_confirmed(self, erp_order_number: str) -> None:
        self._move_to(SyncStatus.CONFIRMED_BY_ERP)
        self.erp_order_number = erp_order_number

    def mark_failed(self, reason: str) -> None:
        self._move_to(SyncStatus.FAILED)
        self.attempts += 1
        self.last_error = reason

    def retry(self) -> None:
        """Remet une commande en erreur dans la file d'envoi."""
        self._move_to(SyncStatus.PENDING)

    def _move_to(self, new_status: SyncStatus) -> None:
        if new_status not in ALLOWED_TRANSITIONS[self.status]:
            raise InvalidTransition(f"{self.status} -> {new_status} interdit")
        self.status = new_status
