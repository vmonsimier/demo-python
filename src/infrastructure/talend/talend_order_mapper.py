from typing import Any

from business.order.order_entity import OrderEntity


class TalendOrderMapper:
    """OrderEntity -> enregistrement plat attendu par le job Talend qui alimente l'AS/400."""

    def map(self, source: OrderEntity) -> dict[str, Any]:
        return {
            "order_ref": source.number.lstrip("#"),
            "customer_email": source.email.lower(),
            "order_date": source.updated_at.strftime("%Y%m%d"),  # AS/400 : dates en AAAAMMJJ
            "lines": [
                {"sku": line.sku.upper(), "qty": line.quantity, "unit_price": str(line.unit_price)}
                for line in source.lines
            ],
        }
