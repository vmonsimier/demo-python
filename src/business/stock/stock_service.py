from collections import Counter

from base.base_service import BaseService
from business.order.order_entity import OrderEntity, SyncStatus
from business.order.order_repository import OrderRepository
from business.stock.ecommerce_stock_gateway import EcommerceStockGateway
from business.stock.erp_stock_gateway import ErpStockGateway
from business.stock.stock_entity import StockEntity


class StockService(BaseService):
    """Cas d'usage : lire le stock ERP, retirer les commandes en vol, publier sur le site."""

    def __init__(
        self,
        order_repository: OrderRepository,
        erp_stock_gateway: ErpStockGateway,
        ecommerce_stock_gateway: EcommerceStockGateway,
    ) -> None:
        self.order_repository = order_repository
        self.erp_stock_gateway = erp_stock_gateway
        self.ecommerce_stock_gateway = ecommerce_stock_gateway

    @staticmethod
    def compute_stock_to_publish(
        erp_stock: list[StockEntity], orders: list[OrderEntity]
    ) -> list[StockEntity]:
        """Stock à publier = stock ERP - quantités des commandes pas encore confirmées par l'ERP."""
        reserved: Counter[str] = Counter()
        for order in orders:
            # Confirmée = déjà dans le stock ERP, ne pas la retirer une seconde fois.
            if order.status is not SyncStatus.CONFIRMED_BY_ERP:
                for line in order.lines:
                    reserved[line.product_ref] += line.quantity
        # Jamais de stock négatif publié : 0 suffit à bloquer la vente.
        return [
            StockEntity(
                product_ref=item.product_ref,
                quantity=max(0, item.quantity - reserved[item.product_ref]),
            )
            for item in erp_stock
        ]

    def publish(self) -> list[StockEntity]:
        stock = self.compute_stock_to_publish(
            self.erp_stock_gateway.read_stock(), self.order_repository.list_unconfirmed()
        )
        self.ecommerce_stock_gateway.publish_stock(stock)
        return stock
