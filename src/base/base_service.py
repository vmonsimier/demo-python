from typing import Any

from base.base_repository import BaseRepository


class BaseService[R: BaseRepository[Any]]:
    """Un service reçoit son repository : l'appelant choisit l'implémentation."""

    def __init__(self, repository: R) -> None:
        self.repository = repository
