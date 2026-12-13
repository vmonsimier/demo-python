from datetime import datetime

from business.order.order_entity import OrderEntity


class ShopifyOrderGateway:
    """SIMULÉ. Relit les commandes Shopify modifiées depuis une date (API Admin).

    Piste : la réconciliation. Un job compare régulièrement ces commandes à notre
    table orders pour rattraper un webhook perdu (Shopify ne garantit pas la livraison).
    """

    def list_orders_updated_since(self, since: datetime) -> list[OrderEntity]:
        raise NotImplementedError("Simulé : réconciliation des commandes Shopify (piste).")
