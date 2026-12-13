"""Contrat de OrderRepository : la même suite tourne sur chaque implémentation.

Le cas postgres utilise DATABASE_URL (voir .env.example) ; il est ignoré si elle est
absente ou si la base est injoignable. Les tables sont vidées avant chaque test.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from psycopg_pool import PoolTimeout

from business.exceptions import OrderAlreadyExists, OrderNotFound
from business.order.order_entity import OrderEntity, OrderLine, SyncStatus
from business.order.order_repository import OrderRepository
from infrastructure.database.order.postgres_order_repository import PostgresOrderRepository
from infrastructure.database.pool import create_pool, database_url
from infrastructure.in_memory.in_memory_order_repository import InMemoryOrderRepository

SCHEMA = Path(__file__).resolve().parents[2] / "src" / "infrastructure" / "database" / "schema.sql"


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def repository(request: pytest.FixtureRequest) -> Iterator[OrderRepository]:
    if request.param == "memory":
        yield InMemoryOrderRepository()
        return

    url = database_url()
    if url is None:
        pytest.skip("DATABASE_URL absente (voir .env.example)")
    pool = create_pool(url, timeout=2)
    try:
        pool.open(wait=True, timeout=2)
    except PoolTimeout:
        pool.close()
        pytest.skip("PostgreSQL injoignable : `docker compose up -d`")
    with pool.connection() as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
        conn.execute("TRUNCATE webhook_inbox, erp_outbox, orders")
    yield PostgresOrderRepository(pool)
    pool.close()


def make_order(external_id: str = "1001", day: int = 1) -> OrderEntity:
    return OrderEntity(
        external_id=external_id,
        updated_at=datetime(2026, 12, day, 10, 30, tzinfo=UTC),
        lines=[
            OrderLine(product_ref="GIEN-01", quantity=6),
            OrderLine(product_ref="LELIEVRE-02", quantity=1),
        ],
    )


def test_added_order_is_read_back(repository: OrderRepository) -> None:
    order = make_order()
    repository.add(order)

    found = repository.get(order.id)

    assert found is not None
    assert found.id == order.id
    assert found.external_id == "1001"
    assert found.status is SyncStatus.PENDING
    assert found.error is None


def test_get_unknown_order_returns_none(repository: OrderRepository) -> None:
    assert repository.get(make_order().id) is None


def test_get_by_external_id(repository: OrderRepository) -> None:
    order = make_order("1001")
    repository.add(order)
    repository.add(make_order("1002"))

    found = repository.get_by_external_id("1001")

    assert found is not None and found.id == order.id
    assert repository.get_by_external_id("inconnue") is None


def test_duplicate_external_id_raises(repository: OrderRepository) -> None:
    repository.add(make_order("1001"))

    with pytest.raises(OrderAlreadyExists):
        repository.add(make_order("1001"))  # autre id, même commande Shopify
    assert len(repository.get_all()) == 1  # rien d'enregistré à moitié


def test_update_of_unknown_order_raises(repository: OrderRepository) -> None:
    with pytest.raises(OrderNotFound):
        repository.update(make_order())


def test_update_writes_both_tables(repository: OrderRepository) -> None:
    order = make_order(day=1)
    repository.add(order)
    order.updated_at = datetime(2026, 12, 2, tzinfo=UTC)  # table orders
    order.lines = [OrderLine(product_ref="GIEN-01", quantity=3)]  # table orders
    order.change_status(SyncStatus.FAILED, error="AS/400 injoignable")  # table erp_outbox

    repository.update(order)

    found = repository.get(order.id)
    assert found is not None
    assert found.updated_at == datetime(2026, 12, 2, tzinfo=UTC)
    assert found.lines == [OrderLine(product_ref="GIEN-01", quantity=3)]
    assert found.status is SyncStatus.FAILED
    assert found.error == "AS/400 injoignable"


def test_stored_order_is_a_copy(repository: OrderRepository) -> None:
    order = make_order()
    repository.add(order)

    order.change_status(SyncStatus.FAILED)  # modifié sans update()

    found = repository.get(order.id)
    assert found is not None and found.status is SyncStatus.PENDING


def test_get_all_is_sorted_by_version(repository: OrderRepository) -> None:
    repository.add(make_order("b", day=3))
    repository.add(make_order("a", day=1))
    repository.add(make_order("c", day=1))

    assert [o.external_id for o in repository.get_all()] == ["a", "c", "b"]


def test_list_unconfirmed_skips_confirmed_orders(repository: OrderRepository) -> None:
    confirmed = make_order("1", day=1)
    confirmed.status = SyncStatus.CONFIRMED_BY_ERP
    failed = make_order("2", day=2)
    failed.status = SyncStatus.FAILED
    for order in (make_order("3", day=3), confirmed, failed):
        repository.add(order)

    assert [o.external_id for o in repository.list_unconfirmed()] == ["2", "3"]


def test_lines_and_date_round_trip(repository: OrderRepository) -> None:
    paris = timezone(timedelta(hours=1))
    order = make_order()
    order.updated_at = datetime(2026, 12, 1, 11, 30, 15, 123456, tzinfo=paris)
    repository.add(order)

    found = repository.get(order.id)

    assert found is not None
    assert found.lines == order.lines  # ordre et quantités conservés
    assert found.updated_at == order.updated_at  # même instant, à la microseconde
