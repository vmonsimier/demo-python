from datetime import UTC
from typing import Any

from business.webhook.webhook_entity import WebhookEntity, WebhookStatus


class WebhookRowMapper:
    """Ligne SQL <-> WebhookEntity. Seul endroit qui connaît les colonnes de webhook_inbox.

    Sans état : les deux méthodes sont des fonctions pures.
    """

    def row_to_webhook(self, row: dict[str, Any]) -> WebhookEntity:
        return WebhookEntity(
            id=row["id"],
            external_id=row["external_id"],
            payload=row["payload"],
            # TIMESTAMPTZ revient dans le fuseau de la session : on le ramène en UTC.
            received_at=row["received_at"].astimezone(UTC),
            status=WebhookStatus(row["status"]),
            error=row["error"],
        )

    def webhook_to_params(self, webhook: WebhookEntity) -> dict[str, Any]:
        return {
            "id": webhook.id,
            "external_id": webhook.external_id,
            "payload": webhook.payload,
            "received_at": webhook.received_at,
            "status": webhook.status.value,
            "error": webhook.error,
        }
