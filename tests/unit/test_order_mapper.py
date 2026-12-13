"""OrderRowMapper : ligne SQL <-> OrderEntity, sans base de données."""

from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from psycopg.types.json import Jsonb

from business.order.order_entity import OrderEntity, OrderLine, SyncStatus
from infrastructure.database.order.order_mapper import OrderRowMapper

mapper = OrderRowMapper()


def make_row(**overrides: Any) -> dict[str, Any]:
    """Ligne telle que la renvoie la jointure orders + erp_outbox."""
    return {
        "id": uuid4(),
        "external_id": "1001",
        "updated_at": datetime(2026, 12, 1, 10, 30, tzinfo=UTC),
        "lines": [{"product_ref": "GIEN-01", "quantity": 6}],
        "status": "FAILED",
        "error": "AS/400 injoignable",
    } | overrides


def test_row_to_order() -> None:
    row = make_row()

    order = mapper.row_to_order(row)

    assert order.id == row["id"]
    assert order.external_id == "1001"
    assert order.lines == [OrderLine(product_ref="GIEN-01", quantity=6)]
    assert order.status is SyncStatus.FAILED
    assert order.error == "AS/400 injoignable"


def test_row_date_is_normalized_to_utc() -> None:
    paris = timezone(timedelta(hours=1))

    order = mapper.row_to_order(make_row(updated_at=datetime(2026, 12, 1, 11, 30, tzinfo=paris)))

    assert order.updated_at == datetime(2026, 12, 1, 10, 30, tzinfo=UTC)
    assert order.updated_at.utcoffset() == timedelta(0)


def test_order_to_params() -> None:
    order = OrderEntity(
        external_id="1001",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        lines=[OrderLine(product_ref="GIEN-01", quantity=6)],
    )

    params = mapper.order_to_params(order)

    assert params["id"] == order.id
    assert params["status"] == "PENDING"
    assert params["error"] is None
    assert isinstance(params["lines"], Jsonb)
    assert params["lines"].obj == [{"product_ref": "GIEN-01", "quantity": 6}]


def test_round_trip() -> None:
    order = OrderEntity(
        external_id="1001",
        updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        lines=[OrderLine("GIEN-01", 6), OrderLine("LELIEVRE-02", 1)],
        status=SyncStatus.SENT_TO_ERP,
    )
    params = mapper.order_to_params(order)

    back = mapper.row_to_order(params | {"lines": params["lines"].obj})

    assert back.id == order.id
    assert back.lines == order.lines
    assert back.updated_at == order.updated_at
    assert back.status is SyncStatus.SENT_TO_ERP
