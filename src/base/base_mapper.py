from abc import ABC, abstractmethod

from base.base_entity import BaseEntity


class BaseMapper[E: BaseEntity, R](ABC):
    """Traduit une entité vers sa représentation de persistance R, et inversement."""

    @abstractmethod
    def to_record(self, entity: E) -> R: ...

    @abstractmethod
    def to_entity(self, record: R) -> E: ...
