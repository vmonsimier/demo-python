from typing import Protocol

from base.base_gateway import BaseGateway
from business.stock.stock_entity import StockEntity


class ErpStockGateway(BaseGateway, Protocol):
    """Interface : lire le stock tenu par l'ERP."""

    def read_stock(self) -> list[StockEntity]:
        raise NotImplementedError
