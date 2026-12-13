from abc import ABC, abstractmethod
from uuid import UUID

from base.base_entity import BaseEntity


class BaseRepository[E: BaseEntity](ABC):
    """Collection d'entités, vue du métier. Le stockage réel est un détail d'infrastructure."""

    @abstractmethod
    def add(self, entity: E) -> None: ...

    @abstractmethod
    def get(self, entity_id: UUID) -> E | None:
        """Renvoie l'entité, ou None si elle n'existe pas."""
