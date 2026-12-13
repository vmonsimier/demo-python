"""Calcul du stock à publier : méthode statique pure, aucun faux objet nécessaire."""

from datetime import UTC, datetime

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus
from business.stock.stock_entity import StockEntity
from business.stock.stock_service import StockService


def order(product_ref: str, quantity: int, status: SyncStatus = SyncStatus.PENDING) -> OrderEntity:
    return OrderEntity(
        external_id=f"{product_ref}-{quantity}",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        lines=[OrderLine(product_ref=product_ref, quantity=quantity)],
        status=status,
    )


ERP_STOCK = [
    StockEntity(product_ref="GIEN-01", quantity=10),
    StockEntity(product_ref="LELIEVRE-02", quantity=5),
]


def test_without_orders_the_erp_stock_is_published() -> None:
    assert StockService.compute_stock_to_publish(ERP_STOCK, []) == ERP_STOCK


def test_unconfirmed_orders_are_deducted() -> None:
    orders = [order("GIEN-01", 3), order("LELIEVRE-02", 2, SyncStatus.FAILED)]

    assert StockService.compute_stock_to_publish(ERP_STOCK, orders) == [
        StockEntity(product_ref="GIEN-01", quantity=7),
        StockEntity(product_ref="LELIEVRE-02", quantity=3),  # FAILED : toujours pas dans l'ERP
    ]


def test_confirmed_orders_are_already_in_the_erp_stock() -> None:
    orders = [order("GIEN-01", 4, SyncStatus.CONFIRMED_BY_ERP)]

    assert StockService.compute_stock_to_publish(ERP_STOCK, orders)[0].quantity == 10


def test_published_stock_never_goes_below_zero() -> None:
    orders = [order("LELIEVRE-02", 8)]

    assert StockService.compute_stock_to_publish(ERP_STOCK, orders)[1].quantity == 0
