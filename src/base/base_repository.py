from typing import Protocol
from uuid import UUID

from base.base_entity import BaseEntity


class BaseRepository[E: BaseEntity](Protocol):
    """Stockage de NOS entités (Postgres, mémoire). Le métier ne voit que cette interface."""

    def add(self, entity: E) -> None:
        raise NotImplementedError

    def update(self, entity: E) -> None:
        raise NotImplementedError

    def get(self, entity_id: UUID) -> E | None:
        """Renvoie l'entité, ou None si elle n'existe pas."""
        raise NotImplementedError

    def get_all(self) -> list[E]:
        raise NotImplementedError
