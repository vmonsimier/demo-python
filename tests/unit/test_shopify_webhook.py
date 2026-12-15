"""Webhook Shopify de bout en bout, via TestClient, avec stockage en mémoire."""

import base64
import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from api.api import create_app
from api.services import Services
from business.order.order_entity import OrderEntity, SyncStatus
from business.order.order_service import OrderService
from business.webhook.webhook_entity import WebhookStatus
from business.webhook.webhook_service import WebhookService
from infrastructure.in_memory.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.in_memory.in_memory_webhook_repository import InMemoryWebhookRepository

SECRET = "test-secret"
URL = "/webhooks/shopify/orders"
BODY = json.dumps(
    {
        "id": 1001,
        "name": "#1001",
        "email": "client@example.com",
        "updated_at": "2026-12-01T10:30:00+00:00",
        "line_items": [{"sku": "GIEN-01", "quantity": 2, "price": "42.00"}],
    }
).encode()


class FakeErpGateway:
    def __init__(self) -> None:
        self.sent: list[OrderEntity] = []

    def send(self, order: OrderEntity) -> None:
        self.sent.append(order)


def headers(webhook_id: str = "webhook-1", body: bytes = BODY) -> dict[str, str]:
    signature = base64.b64encode(hmac.new(SECRET.encode(), body, hashlib.sha256).digest())
    return {"X-Shopify-Webhook-Id": webhook_id, "X-Shopify-Hmac-Sha256": signature.decode()}


@pytest.fixture
def erp() -> FakeErpGateway:
    return FakeErpGateway()


@pytest.fixture
def webhooks() -> InMemoryWebhookRepository:
    return InMemoryWebhookRepository()


@pytest.fixture
def client(
    monkeypatch: pytest.MonkeyPatch, erp: FakeErpGateway, webhooks: InMemoryWebhookRepository
) -> TestClient:
    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", SECRET)
    app = create_app(
        Services(
            order=OrderService(InMemoryOrderRepository(), erp), webhook=WebhookService(webhooks)
        )
    )
    return TestClient(app)


def test_valid_webhook_is_processed(
    client: TestClient, erp: FakeErpGateway, webhooks: InMemoryWebhookRepository
) -> None:
    response = client.post(URL, content=BODY, headers=headers())

    assert response.status_code == 200
    assert response.json() == {"status": "SENT_TO_ERP"}
    webhook = webhooks.get_by_external_id("webhook-1")
    assert webhook is not None
    assert webhook.status is WebhookStatus.PROCESSED
    assert webhook.payload == BODY.decode()  # corps brut gardé : permet de rejouer
    assert [order.external_id for order in erp.sent] == ["1001"]


def test_invalid_signature_is_rejected(client: TestClient, erp: FakeErpGateway) -> None:
    bad = {**headers(), "X-Shopify-Hmac-Sha256": "pas-la-bonne"}

    response = client.post(URL, content=BODY, headers=bad)

    assert response.status_code == 401
    assert erp.sent == []


def test_body_modified_after_signing_is_rejected(client: TestClient) -> None:
    tampered = BODY.replace(b'"quantity": 2', b'"quantity": 200')

    assert client.post(URL, content=tampered, headers=headers()).status_code == 401


def test_same_webhook_delivered_twice_is_processed_once(
    client: TestClient, erp: FakeErpGateway
) -> None:
    client.post(URL, content=BODY, headers=headers("webhook-1"))

    response = client.post(URL, content=BODY, headers=headers("webhook-1"))

    assert response.status_code == 200  # 200 quand même : sinon Shopify renverrait encore
    assert response.json() == {"status": "DUPLICATE"}
    assert len(erp.sent) == 1


def test_same_order_in_two_webhooks_is_stopped_by_the_version_rule(
    client: TestClient, erp: FakeErpGateway
) -> None:
    client.post(URL, content=BODY, headers=headers("webhook-1"))

    response = client.post(URL, content=BODY, headers=headers("webhook-2"))

    assert response.json() == {"status": "OUTDATED"}  # même updated_at : version déjà connue
    assert len(erp.sent) == 1


def test_webhook_without_id_is_rejected(client: TestClient, erp: FakeErpGateway) -> None:
    no_id = {k: v for k, v in headers().items() if k != "X-Shopify-Webhook-Id"}

    assert client.post(URL, content=BODY, headers=no_id).status_code == 400
    assert erp.sent == []


class CrashingRepository(InMemoryOrderRepository):
    """Base en panne au premier appel seulement."""

    def __init__(self) -> None:
        super().__init__()
        self.crashed = False

    def get_by_external_id(self, external_id: str) -> OrderEntity | None:
        if not self.crashed:
            self.crashed = True
            raise ConnectionError("base injoignable")
        return super().get_by_external_id(external_id)


def test_webhook_that_crashed_is_processed_when_shopify_retries(
    monkeypatch: pytest.MonkeyPatch, erp: FakeErpGateway
) -> None:
    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", SECRET)
    webhook_service = WebhookService(InMemoryWebhookRepository())
    app = create_app(
        Services(order=OrderService(CrashingRepository(), erp), webhook=webhook_service)
    )
    client = TestClient(app, raise_server_exceptions=False)

    assert client.post(URL, content=BODY, headers=headers("webhook-1")).status_code == 500

    response = client.post(URL, content=BODY, headers=headers("webhook-1"))  # Shopify réessaie

    assert response.json() == {"status": "SENT_TO_ERP"}  # pas pris pour un doublon
    assert len(erp.sent) == 1


class CrashAfterSaveRepository(InMemoryOrderRepository):
    """La commande est enregistrée, puis la base tombe avant la mise à jour de son statut."""

    def __init__(self) -> None:
        super().__init__()
        self.crashed = False

    def update(self, entity: OrderEntity) -> None:
        if not self.crashed:
            self.crashed = True
            raise ConnectionError("base injoignable")
        super().update(entity)


def test_order_left_pending_by_a_crash_is_sent_when_shopify_retries(
    monkeypatch: pytest.MonkeyPatch, erp: FakeErpGateway
) -> None:
    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", SECRET)
    repository = CrashAfterSaveRepository()
    webhook_service = WebhookService(InMemoryWebhookRepository())
    app = create_app(Services(order=OrderService(repository, erp), webhook=webhook_service))
    client = TestClient(app, raise_server_exceptions=False)

    assert client.post(URL, content=BODY, headers=headers("webhook-1")).status_code == 500

    response = client.post(URL, content=BODY, headers=headers("webhook-1"))  # Shopify réessaie

    assert response.json() == {"status": "SENT_TO_ERP"}  # la commande restée PENDING repart
    assert len(erp.sent) == 2  # « au moins une fois » : c'est à l'ERP d'ignorer le doublon
    saved = repository.get_by_external_id("1001")
    assert saved is not None and saved.status is SyncStatus.SENT_TO_ERP


def test_unreadable_order_is_kept_as_rejected(
    client: TestClient, erp: FakeErpGateway, webhooks: InMemoryWebhookRepository
) -> None:
    body = b'{"id": 1}'

    response = client.post(URL, content=body, headers=headers(body=body))

    assert response.status_code == 200  # sinon Shopify renverrait sans fin
    assert response.json() == {"status": "REJECTED"}
    webhook = webhooks.get_by_external_id("webhook-1")
    assert webhook is not None
    assert webhook.status is WebhookStatus.REJECTED
    assert webhook.error  # la raison est gardée
    assert erp.sent == []


def test_line_without_sku_is_rejected_not_a_server_error(client: TestClient) -> None:
    order = json.loads(BODY)
    order["line_items"][0]["sku"] = None  # produit sans SKU chez Shopify
    body = json.dumps(order).encode()

    response = client.post(URL, content=body, headers=headers(body=body))

    assert response.status_code == 200
    assert response.json() == {"status": "REJECTED"}


def test_rejected_webhook_delivered_again_is_a_duplicate(client: TestClient) -> None:
    body = b'{"id": 1}'
    client.post(URL, content=body, headers=headers(body=body))

    response = client.post(URL, content=body, headers=headers(body=body))

    assert response.json() == {"status": "DUPLICATE"}


def test_app_refuses_to_start_without_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SHOPIFY_WEBHOOK_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="SHOPIFY_WEBHOOK_SECRET"):
        create_app()
