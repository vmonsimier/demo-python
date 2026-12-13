from typing import Any, LiteralString
from uuid import UUID

from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from business.exceptions import OrderAlreadyExists, OrderNotFound
from business.order.order_entity import OrderEntity, SyncStatus
from infrastructure.database.order.order_mapper import OrderRowMapper

# Une commande = une ligne dans orders + une ligne dans erp_outbox (schema.sql).
SELECT_ORDERS = """
    SELECT o.id, o.external_id, o.updated_at, o.lines, x.status, x.error
    FROM orders o
    JOIN erp_outbox x ON x.order_id = o.id
"""
GET_ORDER = SELECT_ORDERS + "WHERE o.id = %(id)s"
GET_ORDER_BY_EXTERNAL_ID = SELECT_ORDERS + "WHERE o.external_id = %(external_id)s"
GET_ALL_ORDERS = SELECT_ORDERS + "ORDER BY o.updated_at, o.external_id"
LIST_UNCONFIRMED_ORDERS = (
    SELECT_ORDERS + "WHERE x.status <> %(confirmed)s ORDER BY o.updated_at, o.external_id"
)

INSERT_ORDER = """
    INSERT INTO orders (id, external_id, updated_at, lines)
    VALUES (%(id)s, %(external_id)s, %(updated_at)s, %(lines)s)
"""
INSERT_ERP_OUTBOX = """
    INSERT INTO erp_outbox (order_id, status, error)
    VALUES (%(id)s, %(status)s, %(error)s)
"""
UPDATE_ORDER = "UPDATE orders SET updated_at = %(updated_at)s, lines = %(lines)s WHERE id = %(id)s"
UPDATE_ERP_OUTBOX = (
    "UPDATE erp_outbox SET status = %(status)s, error = %(error)s WHERE order_id = %(id)s"
)


class PostgresOrderRepository:
    """Stockage des commandes dans PostgreSQL. Aucune exception psycopg n'en sort pour
    les cas prévus par le contrat : elles sont traduites en erreurs métier."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool
        self._mapper = OrderRowMapper()

    def add(self, entity: OrderEntity) -> None:
        params = self._mapper.order_to_params(entity)
        try:
            # Un bloc "with" = une transaction : validée à la sortie, annulée sur exception.
            with self._pool.connection() as conn:
                conn.execute(INSERT_ORDER, params)
                conn.execute(INSERT_ERP_OUTBOX, params)
        except UniqueViolation as error:
            raise OrderAlreadyExists(f"Commande {entity.external_id} déjà présente") from error

    def update(self, entity: OrderEntity) -> None:
        params = self._mapper.order_to_params(entity)
        with self._pool.connection() as conn:
            if conn.execute(UPDATE_ORDER, params).rowcount == 0:
                raise OrderNotFound(f"Commande {entity.id} inconnue")
            conn.execute(UPDATE_ERP_OUTBOX, params)

    def get(self, entity_id: UUID) -> OrderEntity | None:
        orders = self._fetch(GET_ORDER, {"id": entity_id})
        return orders[0] if orders else None

    def get_all(self) -> list[OrderEntity]:
        return self._fetch(GET_ALL_ORDERS)

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        orders = self._fetch(GET_ORDER_BY_EXTERNAL_ID, {"external_id": external_id})
        return orders[0] if orders else None

    def list_unconfirmed(self) -> list[OrderEntity]:
        params = {"confirmed": SyncStatus.CONFIRMED_BY_ERP.value}
        return self._fetch(LIST_UNCONFIRMED_ORDERS, params)

    def _fetch(
        self, query: LiteralString, params: dict[str, Any] | None = None
    ) -> list[OrderEntity]:
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, params)
            return [self._mapper.row_to_order(row) for row in cursor.fetchall()]
