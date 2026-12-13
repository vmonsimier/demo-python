from typing import Protocol

from base.base_gateway import BaseGateway
from business.stock.stock_entity import StockEntity


class EcommerceStockGateway(BaseGateway, Protocol):
    """Interface : publier le stock disponible sur le site e-commerce."""

    def publish_stock(self, stock: list[StockEntity]) -> None:
        raise NotImplementedError
