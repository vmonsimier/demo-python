"""Repository PostgreSQL, contre une vraie base.

Base utilisée : DATABASE_URL, ou à défaut celle du docker-compose.
Les tests sont ignorés si elle n'est pas joignable.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from psycopg_pool import ConnectionPool, PoolTimeout

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus
from infrastructure.database.database import create_pool, database_url
from infrastructure.database.postgres_order_repository import PostgresOrderRepository

SCHEMA = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


@pytest.fixture
def repository() -> Iterator[PostgresOrderRepository]:
    pool: ConnectionPool = create_pool(database_url(), timeout=2)
    try:
        pool.wait(timeout=2)
    except PoolTimeout:
        pool.close()
        pytest.skip("PostgreSQL indisponible : `docker compose up -d` ou DATABASE_URL")
    with pool.connection() as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
        conn.execute("TRUNCATE webhook_inbox, erp_outbox, orders")
    yield PostgresOrderRepository(pool)
    pool.close()


def make_order(external_id: str = "1001") -> OrderEntity:
    return OrderEntity(
        external_id=external_id,
        number="#1001",
        email="client@example.com",
        updated_at=datetime(2026, 12, 1, 10, 30, tzinfo=UTC),
        lines=[
            OrderLine(sku="GIEN-01", quantity=6, unit_price=Decimal("42.00")),
            OrderLine(sku="LELIEVRE-02", quantity=1, unit_price=Decimal("89.90")),
        ],
    )


def test_added_order_is_read_back(repository: PostgresOrderRepository) -> None:
    order = make_order()
    repository.add(order)

    found = repository.get_by_external_id("1001")

    assert found is not None
    assert found.id == order.id
    assert found.lines == order.lines  # ordre des lignes et Decimal conservés
    assert found.updated_at == order.updated_at
    assert found.status is SyncStatus.PENDING


def test_update_persists_the_status_change(repository: PostgresOrderRepository) -> None:
    order = make_order()
    repository.add(order)
    order.mark_failed("AS/400 injoignable")

    repository.update(order)

    found = repository.get(order.id)
    assert found is not None
    assert found.status is SyncStatus.FAILED
    assert found.last_error == "AS/400 injoignable"
    assert found.attempts == 1


def test_update_of_unknown_order_raises(repository: PostgresOrderRepository) -> None:
    with pytest.raises(ValueError):
        repository.update(make_order())


def test_get_all_returns_every_order(repository: PostgresOrderRepository) -> None:
    repository.add(make_order("1"))
    repository.add(make_order("2"))

    assert sorted(o.external_id for o in repository.get_all()) == ["1", "2"]


def test_webhook_is_registered_only_once(repository: PostgresOrderRepository) -> None:
    assert repository.register_webhook("webhook-1", "{}") is True
    assert repository.register_webhook("webhook-1", "{}") is False


def test_list_unconfirmed_skips_confirmed_orders(repository: PostgresOrderRepository) -> None:
    pending, confirmed = make_order("1"), make_order("2")
    confirmed.mark_sent_to_erp()
    confirmed.mark_confirmed("AS400-9")
    repository.add(pending)
    repository.add(confirmed)

    assert [o.external_id for o in repository.list_unconfirmed()] == ["1"]
