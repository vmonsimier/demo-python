"""Calcul du stock à publier : fonction pure, aucun faux objet nécessaire."""

from datetime import UTC, datetime
from decimal import Decimal

from business.order.order_entity import OrderEntity, OrderLine
from business.stock.stock_entity import StockEntity
from business.stock.stock_service import compute_stock_to_publish


def order(sku: str, quantity: int) -> OrderEntity:
    return OrderEntity(
        external_id=f"{sku}-{quantity}",
        number="#1",
        email="",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        lines=[OrderLine(sku=sku, quantity=quantity, unit_price=Decimal("1"))],
    )


def confirmed(o: OrderEntity) -> OrderEntity:
    o.mark_sent_to_erp()
    o.mark_confirmed("AS400-1")
    return o


def failed(o: OrderEntity) -> OrderEntity:
    o.mark_failed("ERP en panne")
    return o


ERP_STOCK = [StockEntity(sku="GIEN-01", quantity=10), StockEntity(sku="LELIEVRE-02", quantity=5)]


def test_without_orders_the_erp_stock_is_published() -> None:
    assert compute_stock_to_publish(ERP_STOCK, []) == ERP_STOCK


def test_unconfirmed_orders_are_deducted() -> None:
    orders = [order("GIEN-01", 3), failed(order("LELIEVRE-02", 2))]

    assert compute_stock_to_publish(ERP_STOCK, orders) == [
        StockEntity(sku="GIEN-01", quantity=7),
        StockEntity(sku="LELIEVRE-02", quantity=3),  # FAILED : toujours pas dans l'ERP
    ]


def test_confirmed_orders_are_already_in_the_erp_stock() -> None:
    orders = [confirmed(order("GIEN-01", 4))]

    assert compute_stock_to_publish(ERP_STOCK, orders)[0] == StockEntity(sku="GIEN-01", quantity=10)


def test_published_stock_never_goes_below_zero() -> None:
    orders = [order("LELIEVRE-02", 8)]

    assert compute_stock_to_publish(ERP_STOCK, orders)[1] == StockEntity(
        sku="LELIEVRE-02", quantity=0
    )
