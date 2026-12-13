from business.stock.stock_entity import StockEntity


class ShopifyStockGateway:
    """SIMULÉ. Publie le stock sur Shopify (implémente EcommerceStockGateway).

    En vrai : mutation GraphQL inventorySetQuantities, par lots, avec la référence
    produit (sku chez Shopify) convertie en inventoryItemId.
    """

    def publish_stock(self, stock: list[StockEntity]) -> None:
        raise NotImplementedError("Simulé : publication du stock sur Shopify.")
