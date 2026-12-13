from dataclasses import dataclass


@dataclass(frozen=True)
class StockEntity:
    """Quantité disponible d'un article. Le sku suffit à l'identifier."""

    sku: str
    quantity: int
