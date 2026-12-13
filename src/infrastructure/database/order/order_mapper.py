from datetime import UTC
from typing import Any

from psycopg.types.json import Jsonb

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus


class OrderRowMapper:
    """Ligne SQL <-> OrderEntity. Seul endroit qui connaît les colonnes de orders et erp_outbox.

    Sans état : les deux méthodes sont des fonctions pures.
    """

    def row_to_order(self, row: dict[str, Any]) -> OrderEntity:
        """Ligne de la jointure orders + erp_outbox -> OrderEntity."""
        return OrderEntity(
            id=row["id"],
            external_id=row["external_id"],
            # TIMESTAMPTZ revient dans le fuseau de la session : on le ramène en UTC.
            updated_at=row["updated_at"].astimezone(UTC),
            lines=[
                OrderLine(product_ref=line["product_ref"], quantity=int(line["quantity"]))
                for line in row["lines"]
            ],
            status=SyncStatus(row["status"]),
            error=row["error"],
        )

    def order_to_params(self, order: OrderEntity) -> dict[str, Any]:
        """OrderEntity -> paramètres nommés des requêtes, pour les deux tables."""
        return {
            # orders
            "id": order.id,
            "external_id": order.external_id,
            "updated_at": order.updated_at,
            "lines": Jsonb(
                [
                    {"product_ref": line.product_ref, "quantity": line.quantity}
                    for line in order.lines
                ]
            ),
            # erp_outbox (order_id = id)
            "status": order.status.value,
            "error": order.error,
        }
