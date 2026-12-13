from collections import Counter

from base.base_service import BaseService
from business.order.order_entity import OrderEntity
from business.order.order_repository import OrderRepository
from business.stock.ecommerce_stock_gateway import EcommerceStockGateway
from business.stock.erp_stock_gateway import ErpStockGateway
from business.stock.stock_entity import StockEntity


def compute_stock_to_publish(
    erp_stock: list[StockEntity], orders: list[OrderEntity]
) -> list[StockEntity]:
    """Stock à publier = stock ERP - quantités des commandes pas encore confirmées par l'ERP.

    Fonction pure : pas d'accès réseau ni base, donc triviale à tester.
    """
    reserved: Counter[str] = Counter()
    for order in orders:
        if order.reserves_stock:
            for line in order.lines:
                reserved[line.sku] += line.quantity
    # Jamais de stock négatif publié : 0 suffit à bloquer la vente.
    return [
        StockEntity(sku=item.sku, quantity=max(0, item.quantity - reserved[item.sku]))
        for item in erp_stock
    ]


class StockService(BaseService):
    """Cas d'usage : lire le stock ERP, retirer les commandes en vol, publier sur le site."""

    def __init__(
        self,
        repository: OrderRepository,
        erp_stock_gateway: ErpStockGateway,
        ecommerce_stock_gateway: EcommerceStockGateway,
    ) -> None:
        self.repository = repository
        self.erp_stock_gateway = erp_stock_gateway
        self.ecommerce_stock_gateway = ecommerce_stock_gateway

    def publish(self) -> list[StockEntity]:
        stock = compute_stock_to_publish(
            self.erp_stock_gateway.read_stock(), self.repository.list_unconfirmed()
        )
        self.ecommerce_stock_gateway.publish_stock(stock)
        return stock
