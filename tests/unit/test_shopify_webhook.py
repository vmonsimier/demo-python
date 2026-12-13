"""Webhook Shopify de bout en bout, via TestClient, avec stockage en mémoire."""

import base64
import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from api.api import create_app
from business.order.order_entity import OrderEntity
from business.order.order_service import OrderService
from infrastructure.in_memory.in_memory_order_repository import InMemoryOrderRepository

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
def client(monkeypatch: pytest.MonkeyPatch, erp: FakeErpGateway) -> TestClient:
    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", SECRET)
    return TestClient(create_app(OrderService(InMemoryOrderRepository(), erp)))


def test_valid_webhook_is_processed(client: TestClient, erp: FakeErpGateway) -> None:
    response = client.post(URL, content=BODY, headers=headers())

    assert response.status_code == 200
    assert response.json() == {"status": "SENT_TO_ERP"}
    assert [order.external_id for order in erp.sent] == ["1001"]


def test_invalid_signature_is_rejected(client: TestClient, erp: FakeErpGateway) -> None:
    bad = {**headers(), "X-Shopify-Hmac-Sha256": "pas-la-bonne"}

    response = client.post(URL, content=BODY, headers=bad)

    assert response.status_code == 401
    assert erp.sent == []


def test_body_modified_after_signing_is_rejected(client: TestClient) -> None:
    tampered = BODY.replace(b'"quantity": 2', b'"quantity": 200')

    assert client.post(URL, content=tampered, headers=headers()).status_code == 401


def test_same_order_sent_twice_reaches_the_erp_once(
    client: TestClient, erp: FakeErpGateway
) -> None:
    client.post(URL, content=BODY, headers=headers())

    response = client.post(URL, content=BODY, headers=headers())

    assert response.status_code == 200  # 200 quand même : sinon Shopify renverrait encore
    assert response.json() == {"status": "OUTDATED"}  # même updated_at : version déjà connue
    assert len(erp.sent) == 1


def test_unreadable_order_is_rejected(client: TestClient) -> None:
    body = b'{"id": 1}'

    assert client.post(URL, content=body, headers=headers(body=body)).status_code == 422


def test_line_without_sku_is_rejected_not_a_server_error(client: TestClient) -> None:
    order = json.loads(BODY)
    order["line_items"][0]["sku"] = None  # produit sans SKU chez Shopify
    body = json.dumps(order).encode()

    response = client.post(URL, content=body, headers=headers(body=body))

    assert response.status_code == 422


def test_app_refuses_to_start_without_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SHOPIFY_WEBHOOK_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="SHOPIFY_WEBHOOK_SECRET"):
        create_app(OrderService(InMemoryOrderRepository(), FakeErpGateway()))
