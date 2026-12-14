"""Statuts d'un webhook : transitions portées par l'entité."""

import pytest

from business.exceptions import InvalidTransition
from business.webhook.webhook_entity import WebhookEntity, WebhookStatus


def make_webhook() -> WebhookEntity:
    return WebhookEntity(external_id="webhook-1", payload='{"id": 1001}')


def test_new_webhook_is_received_and_not_handled() -> None:
    webhook = make_webhook()

    assert webhook.status is WebhookStatus.RECEIVED
    assert not webhook.is_handled


@pytest.mark.parametrize("status", [WebhookStatus.PROCESSED, WebhookStatus.REJECTED])
def test_processed_or_rejected_webhook_is_handled(status: WebhookStatus) -> None:
    webhook = make_webhook()

    webhook.change_status(status)

    assert webhook.is_handled


def test_rejected_webhook_keeps_the_reason() -> None:
    webhook = make_webhook()

    webhook.change_status(WebhookStatus.REJECTED, error="Ligne sans sku")

    assert webhook.error == "Ligne sans sku"


def test_rejected_webhook_can_be_replayed() -> None:
    webhook = make_webhook()
    webhook.change_status(WebhookStatus.REJECTED, error="Ligne sans sku")

    webhook.change_status(WebhookStatus.RECEIVED)

    assert not webhook.is_handled
    assert webhook.error is None


def test_processed_webhook_is_final() -> None:
    webhook = make_webhook()
    webhook.change_status(WebhookStatus.PROCESSED)

    with pytest.raises(InvalidTransition):
        webhook.change_status(WebhookStatus.RECEIVED)
