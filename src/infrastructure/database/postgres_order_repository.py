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

    def add(self, entity: OrderEntity) -> None:
        # Un seul bloc "with" = une seule transaction : commande et statut ensemble, ou rien.
        with self.pool.connection() as conn:
            conn.execute(
                """INSERT INTO orders (id, external_id, number, email, updated_at, lines)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (
                    entity.id,
                    entity.external_id,
                    entity.number,
                    entity.email,
                    entity.updated_at,
                    _lines_json(entity),
                ),
            )
            conn.execute(
                """INSERT INTO erp_outbox (order_id, status, attempts, last_error, erp_order_number)
                   VALUES (%s, %s, %s, %s, %s)""",
                (
                    entity.id,
                    entity.status,
                    entity.attempts,
                    entity.last_error,
                    entity.erp_order_number,
                ),
            )

    def update(self, entity: OrderEntity) -> None:
        with self.pool.connection() as conn:
            cursor = conn.execute(
                """UPDATE orders SET number = %s, email = %s, updated_at = %s, lines = %s
                   WHERE id = %s""",
                (entity.number, entity.email, entity.updated_at, _lines_json(entity), entity.id),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"Commande {entity.id} inconnue")
            conn.execute(
                """UPDATE erp_outbox SET status = %s, attempts = %s, last_error = %s,
                       erp_order_number = %s
                   WHERE order_id = %s""",
                (
                    entity.status,
                    entity.attempts,
                    entity.last_error,
                    entity.erp_order_number,
                    entity.id,
                ),
            )

    def get(self, entity_id: UUID) -> OrderEntity | None:
        rows = self._select("WHERE o.id = %s", entity_id)
        return rows[0] if rows else None

    def get_all(self) -> list[OrderEntity]:
        return self._select()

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

    def _select(self, where: str = "", *params: Any) -> list[OrderEntity]:
        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(SELECT_ORDER + where, params)
            return [_to_entity(row) for row in cursor.fetchall()]


def _lines_json(entity: OrderEntity) -> Jsonb:
    """Lignes de commande -> JSONB (prix en texte : le JSON n'a pas de Decimal)."""
    return Jsonb(
        [
            {"sku": line.sku, "quantity": line.quantity, "unit_price": str(line.unit_price)}
            for line in entity.lines
        ]
    )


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
