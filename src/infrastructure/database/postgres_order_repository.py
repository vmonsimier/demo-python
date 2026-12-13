from decimal import Decimal
from typing import Any
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus

SELECT_ORDER = """
    SELECT o.id, o.external_id, o.number, o.email, o.updated_at, o.lines,
           x.status, x.attempts, x.last_error, x.erp_order_number
    FROM orders o JOIN erp_outbox x ON x.order_id = o.id
"""


class PostgresOrderRepository:
    """Stockage des commandes dans PostgreSQL (tables orders, erp_outbox, webhook_inbox)."""

    def __init__(self, pool: ConnectionPool) -> None:
        self.pool = pool

    def save(self, entity: OrderEntity) -> None:
        lines = [
            {"sku": line.sku, "quantity": line.quantity, "unit_price": str(line.unit_price)}
            for line in entity.lines
        ]
        # Un seul bloc "with" = une seule transaction : commande et statut ensemble, ou rien.
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO orders (id, external_id, number, email, updated_at, lines)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (id) DO UPDATE SET number = EXCLUDED.number,
                       email = EXCLUDED.email, updated_at = EXCLUDED.updated_at,
                       lines = EXCLUDED.lines""",
                (
                    entity.id,
                    entity.external_id,
                    entity.number,
                    entity.email,
                    entity.updated_at,
                    Jsonb(lines),
                ),
            )
            conn.execute(
                """INSERT INTO erp_outbox (order_id, status, attempts, last_error, erp_order_number)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (order_id) DO UPDATE SET status = EXCLUDED.status,
                       attempts = EXCLUDED.attempts, last_error = EXCLUDED.last_error,
                       erp_order_number = EXCLUDED.erp_order_number""",
                (
                    entity.id,
                    entity.status,
                    entity.attempts,
                    entity.last_error,
                    entity.erp_order_number,
                ),
            )

    def get(self, entity_id: UUID) -> OrderEntity | None:
        rows = self._select("WHERE o.id = %s", entity_id)
        return rows[0] if rows else None

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        rows = self._select("WHERE o.external_id = %s", external_id)
        return rows[0] if rows else None

    def register_webhook(self, webhook_id: str, payload: str) -> bool:
        # La contrainte UNIQUE fait le travail, même avec plusieurs instances de l'API.
        with self.pool.connection() as conn:
            cursor = conn.execute(
                """INSERT INTO webhook_inbox (webhook_id, payload) VALUES (%s, %s)
                   ON CONFLICT (webhook_id) DO NOTHING""",
                (webhook_id, payload),
            )
            return cursor.rowcount == 1

    def list_unconfirmed(self) -> list[OrderEntity]:
        return self._select("WHERE x.status <> %s", SyncStatus.CONFIRMED_BY_ERP)

    def _select(self, where: str, value: Any) -> list[OrderEntity]:
        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(SELECT_ORDER + where, (value,))
            return [_to_entity(row) for row in cursor.fetchall()]


def _to_entity(row: dict[str, Any]) -> OrderEntity:
    """Ligne SQL -> OrderEntity."""
    return OrderEntity(
        id=row["id"],
        external_id=row["external_id"],
        number=row["number"],
        email=row["email"],
        updated_at=row["updated_at"],
        lines=[
            OrderLine(
                sku=line["sku"], quantity=line["quantity"], unit_price=Decimal(line["unit_price"])
            )
            for line in row["lines"]
        ],
        status=SyncStatus(row["status"]),
        attempts=row["attempts"],
        last_error=row["last_error"],
        erp_order_number=row["erp_order_number"],
    )
