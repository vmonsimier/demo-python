"""ShopifyOrderMapper : JSON Shopify -> OrderEntity."""

from datetime import UTC, datetime

import pytest

from business.order.order_entity import OrderLine, SyncStatus
from infrastructure.shopify.shopify_order_mapper import ShopifyOrderMapper

PAYLOAD = {
    "id": 5800000001001,
    "name": "#1001",
    "email": "client@example.com",
    "updated_at": "2026-12-01T10:30:00+00:00",
    "line_items": [
        {"sku": "GIEN-01", "quantity": 6, "price": "42.00"},
        {"sku": "LELIEVRE-02", "quantity": 1, "price": "89.90"},
    ],
}


def test_maps_a_shopify_order() -> None:
    order = ShopifyOrderMapper().map(PAYLOAD)

    assert order.external_id == "5800000001001"  # id numérique Shopify -> texte
    assert order.updated_at == datetime(2026, 12, 1, 10, 30, tzinfo=UTC)
    assert order.lines == [  # sku Shopify -> product_ref ; le reste est ignoré
        OrderLine(product_ref="GIEN-01", quantity=6),
        OrderLine(product_ref="LELIEVRE-02", quantity=1),
    ]
    assert order.status is SyncStatus.PENDING


def test_sku_is_normalized_to_uppercase() -> None:
    payload = {**PAYLOAD, "line_items": [{"sku": " gien-01 ", "quantity": 6}]}

    order = ShopifyOrderMapper().map(payload)

    assert order.lines == [OrderLine(product_ref="GIEN-01", quantity=6)]  # comme dans l'ERP


def test_missing_field_raises() -> None:
    payload = {key: value for key, value in PAYLOAD.items() if key != "line_items"}

    with pytest.raises(KeyError):
        ShopifyOrderMapper().map(payload)


@pytest.mark.parametrize("sku", [None, "", "  "])
def test_line_without_sku_raises(sku: str | None) -> None:
    payload = {**PAYLOAD, "line_items": [{"sku": sku, "quantity": 1, "title": "Coussin"}]}

    with pytest.raises(ValueError, match="sans sku"):
        ShopifyOrderMapper().map(payload)
