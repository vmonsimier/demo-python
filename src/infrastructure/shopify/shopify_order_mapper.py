from datetime import datetime
from typing import Any

from business.order.order_entity import OrderEntity, OrderLine


class ShopifyOrderMapper:
    """JSON de commande Shopify -> OrderEntity. Seul endroit qui connaît le format Shopify.

    Lève ValueError, KeyError ou TypeError si la commande est illisible.
    """

    def map(self, source: dict[str, Any]) -> OrderEntity:
        return OrderEntity(
            external_id=str(source["id"]),
            updated_at=datetime.fromisoformat(source["updated_at"]),
            lines=[
                OrderLine(product_ref=self._product_ref(item), quantity=int(item["quantity"]))
                for item in source["line_items"]
            ],
        )

    @staticmethod
    def _product_ref(item: dict[str, Any]) -> str:
        """Shopify appelle la référence produit "sku" ; chez nous, c'est product_ref.

        Normalisée en majuscules dès l'entrée : l'ERP stocke ses références ainsi,
        et le calcul du stock compare les deux.
        """
        sku = item.get("sku")
        if not isinstance(sku, str) or not sku.strip():
            # Produit sans SKU chez Shopify : impossible de le retrouver dans l'ERP.
            raise ValueError(f"Ligne sans sku : {item.get('title', item)}")
        return sku.strip().upper()
