from typing import Any

from business.order.order_entity import OrderEntity


class TalendOrderMapper:
    """OrderEntity -> enregistrement plat attendu par le job Talend qui alimente l'AS/400."""

    def map(self, source: OrderEntity) -> dict[str, Any]:
        return {
            "order_ref": source.external_id,
            "order_date": source.updated_at.strftime("%Y%m%d"),  # AS/400 : dates en AAAAMMJJ
            "lines": [
                {"article_code": line.product_ref.upper(), "qty": line.quantity}
                for line in source.lines
            ],
        }
