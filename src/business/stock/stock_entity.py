from dataclasses import dataclass


@dataclass(frozen=True)
class StockEntity:
    """Quantité disponible d'un article à un instant donné.

    Immuable, sans id : deux stocks avec la même référence et la même quantité sont égaux.
    """

    product_ref: str
    quantity: int
