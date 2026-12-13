"""Repository PostgreSQL, contre une vraie base.

Base utilisée : DATABASE_URL, ou à défaut celle du docker-compose.
Les tests sont ignorés si elle n'est pas joignable.
"""

import os
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import psycopg
import pytest

from business.order.order_entity import OrderEntity, OrderLine, OrderStatus
from infrastructure.postgres_order_repository import PostgresOrderRepository

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://demo:demo@localhost:5432/orders")
SCHEMA = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"

Connection = psycopg.Connection[tuple[Any, ...]]


def connect() -> Connection:
    # autocommit : seule la transaction ouverte par le repository regroupe les écritures.
    return psycopg.connect(DATABASE_URL, autocommit=True, connect_timeout=2)


def line(product_id: str, quantity: int = 1, unit_price: str = "10.00") -> OrderLine:
    return OrderLine(product_id=product_id, quantity=quantity, unit_price=Decimal(unit_price))


@pytest.fixture
def conn() -> Iterator[Connection]:
    try:
        connection = connect()
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL indisponible : `docker compose up -d` ou DATABASE_URL")
    with connection:
        connection.execute(SCHEMA.read_bytes())
        connection.execute("TRUNCATE order_lines, orders")
        yield connection


def test_saved_order_is_read_back_from_another_connection(conn: Connection) -> None:
    order = OrderEntity(lines=[line("BOOK", 2, "10.00"), line("PEN", 3, "0.50")])

    PostgresOrderRepository(conn).add(order)
    with connect() as other:
        found = PostgresOrderRepository(other).get(order.id)

    assert found is not None
    assert found.id == order.id
    assert found.status is OrderStatus.DRAFT
    assert found.lines == order.lines  # ordre des lignes et Decimal conservés
    assert found.total == Decimal("21.50")


def test_get_unknown_order_returns_none(conn: Connection) -> None:
    assert PostgresOrderRepository(conn).get(uuid4()) is None


def test_status_is_persisted(conn: Connection) -> None:
    order = OrderEntity(lines=[line("BOOK")], status=OrderStatus.SENT)
    repository = PostgresOrderRepository(conn)

    repository.add(order)

    found = repository.get(order.id)
    assert found is not None
    assert found.status is OrderStatus.SENT


def test_order_and_lines_are_saved_in_a_single_transaction(conn: Connection) -> None:
    order = OrderEntity(lines=[line("BOOK"), line("PEN")])
    # Contourne la validation du modèle : la 2e ligne viole le CHECK (quantity > 0)
    # du schéma, donc l'insertion échoue après celle de la commande.
    object.__setattr__(order.lines[1], "quantity", 0)
    repository = PostgresOrderRepository(conn)

    with pytest.raises(psycopg.errors.CheckViolation):
        repository.add(order)

    assert repository.get(order.id) is None
