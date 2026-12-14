from typing import Any, LiteralString
from uuid import UUID

from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from business.exceptions import WebhookAlreadyExists, WebhookNotFound
from business.webhook.webhook_entity import WebhookEntity
from infrastructure.database.webhook.webhook_mapper import WebhookRowMapper

SELECT_WEBHOOKS = """
    SELECT id, external_id, payload, received_at, status, error
    FROM webhook_inbox
"""
GET_WEBHOOK = SELECT_WEBHOOKS + "WHERE id = %(id)s"
GET_WEBHOOK_BY_EXTERNAL_ID = SELECT_WEBHOOKS + "WHERE external_id = %(external_id)s"
GET_ALL_WEBHOOKS = SELECT_WEBHOOKS + "ORDER BY received_at, external_id"

INSERT_WEBHOOK = """
    INSERT INTO webhook_inbox (id, external_id, payload, received_at, status, error)
    VALUES (%(id)s, %(external_id)s, %(payload)s, %(received_at)s, %(status)s, %(error)s)
"""
UPDATE_WEBHOOK = "UPDATE webhook_inbox SET status = %(status)s, error = %(error)s WHERE id = %(id)s"


class PostgresWebhookRepository:
    """Stockage des webhooks dans PostgreSQL (table webhook_inbox). Les erreurs psycopg
    prévues par le contrat sont traduites en erreurs métier."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool
        self._mapper = WebhookRowMapper()

    def add(self, entity: WebhookEntity) -> None:
        try:
            with self._pool.connection() as conn:
                conn.execute(INSERT_WEBHOOK, self._mapper.webhook_to_params(entity))
        except UniqueViolation as error:
            # La contrainte UNIQUE tient aussi avec plusieurs instances de l'API.
            raise WebhookAlreadyExists(f"Webhook {entity.external_id} déjà présent") from error

    def update(self, entity: WebhookEntity) -> None:
        """Seuls le statut et l'erreur changent : le webhook reçu, lui, ne change pas."""
        with self._pool.connection() as conn:
            if conn.execute(UPDATE_WEBHOOK, self._mapper.webhook_to_params(entity)).rowcount == 0:
                raise WebhookNotFound(f"Webhook {entity.id} inconnu")

    def get(self, entity_id: UUID) -> WebhookEntity | None:
        webhooks = self._fetch(GET_WEBHOOK, {"id": entity_id})
        return webhooks[0] if webhooks else None

    def get_all(self) -> list[WebhookEntity]:
        return self._fetch(GET_ALL_WEBHOOKS)

    def get_by_external_id(self, external_id: str) -> WebhookEntity | None:
        webhooks = self._fetch(GET_WEBHOOK_BY_EXTERNAL_ID, {"external_id": external_id})
        return webhooks[0] if webhooks else None

    def _fetch(
        self, query: LiteralString, params: dict[str, Any] | None = None
    ) -> list[WebhookEntity]:
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cursor:
            cursor.execute(query, params)
            return [self._mapper.row_to_webhook(row) for row in cursor.fetchall()]
