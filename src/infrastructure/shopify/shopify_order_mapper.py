from datetime import datetime
from typing import Any

from business.order.order_entity import OrderEntity, OrderLine


class ShopifyOrderMapper:
    """JSON de commande Shopify -> OrderEntity. Seul endroit qui connaît le format Shopify."""

    def map(self, source: dict[str, Any]) -> OrderEntity:
        return OrderEntity(
            external_id=str(source["id"]),
            updated_at=datetime.fromisoformat(source["updated_at"]),
            lines=[
                # Shopify appelle la référence produit "sku" ; chez nous, c'est product_ref.
                OrderLine(product_ref=item["sku"], quantity=int(item["quantity"]))
                for item in source["line_items"]
            ],
        )
