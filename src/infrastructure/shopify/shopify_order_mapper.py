from datetime import datetime
from decimal import Decimal
from typing import Any

from business.order.order_entity import OrderEntity, OrderLine


class ShopifyOrderMapper:
    """JSON de commande Shopify -> OrderEntity. Seul endroit qui connaît le format Shopify."""

    def map(self, source: dict[str, Any]) -> OrderEntity:
        return OrderEntity(
            external_id=str(source["id"]),
            number=source["name"],  # "#1001"
            email=source.get("email") or "",
            updated_at=datetime.fromisoformat(source["updated_at"]),
            lines=[
                OrderLine(
                    sku=item["sku"],
                    quantity=int(item["quantity"]),
                    unit_price=Decimal(item["price"]),  # Shopify envoie les prix en texte
                )
                for item in source["line_items"]
            ],
        )
