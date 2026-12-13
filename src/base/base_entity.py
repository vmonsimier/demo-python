from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass(eq=False, kw_only=True)
class BaseEntity:
    """Une entité est définie par son identifiant, pas par ses attributs.

    Les sous-classes se déclarent avec @dataclass(eq=False) pour conserver
    cette égalité par identifiant.
    """

    id: UUID = field(default_factory=uuid4)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, type(self)) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self.id)
