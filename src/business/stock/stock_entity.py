from dataclasses import dataclass


@dataclass(frozen=True)
class StockEntity:
    """Quantité disponible d'un article. La référence produit suffit à l'identifier."""

    product_ref: str
    quantity: int
