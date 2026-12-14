"""Contrat de WebhookRepository : la même suite tourne sur chaque implémentation.

Le cas postgres utilise DATABASE_URL (voir .env.example) ; il est ignoré si elle est
absente ou si la base est injoignable. La table est vidée avant chaque test.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from psycopg_pool import PoolTimeout

from business.exceptions import WebhookAlreadyExists, WebhookNotFound
from business.webhook.webhook_entity import WebhookEntity, WebhookStatus
from business.webhook.webhook_repository import WebhookRepository
from infrastructure.database.pool import create_pool, database_url
from infrastructure.database.webhook.postgres_webhook_repository import PostgresWebhookRepository
from infrastructure.in_memory.in_memory_webhook_repository import InMemoryWebhookRepository

SCHEMA = Path(__file__).resolve().parents[2] / "src" / "infrastructure" / "database" / "schema.sql"


@pytest.fixture(params=["memory", pytest.param("postgres", marks=pytest.mark.postgres)])
def repository(request: pytest.FixtureRequest) -> Iterator[WebhookRepository]:
    if request.param == "memory":
        yield InMemoryWebhookRepository()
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
        conn.execute("TRUNCATE webhook_inbox")
    yield PostgresWebhookRepository(pool)
    pool.close()


def make_webhook(external_id: str = "webhook-1", day: int = 1) -> WebhookEntity:
    return WebhookEntity(
        external_id=external_id,
        payload='{"id": 1001, "note": "é"}',
        received_at=datetime(2026, 12, day, 10, 30, tzinfo=UTC),
    )


def test_added_webhook_is_read_back(repository: WebhookRepository) -> None:
    webhook = make_webhook()
    repository.add(webhook)

    found = repository.get(webhook.id)

    assert found is not None
    assert found.id == webhook.id
    assert found.external_id == "webhook-1"
    assert found.payload == '{"id": 1001, "note": "é"}'  # corps brut, non modifié
    assert found.status is WebhookStatus.RECEIVED
    assert found.error is None


def test_get_unknown_webhook_returns_none(repository: WebhookRepository) -> None:
    assert repository.get(make_webhook().id) is None


def test_get_by_external_id(repository: WebhookRepository) -> None:
    webhook = make_webhook("webhook-1")
    repository.add(webhook)
    repository.add(make_webhook("webhook-2"))

    found = repository.get_by_external_id("webhook-1")

    assert found is not None and found.id == webhook.id
    assert repository.get_by_external_id("inconnu") is None


def test_duplicate_external_id_raises(repository: WebhookRepository) -> None:
    repository.add(make_webhook("webhook-1"))

    with pytest.raises(WebhookAlreadyExists):
        repository.add(make_webhook("webhook-1"))  # autre id, même livraison
    assert len(repository.get_all()) == 1


def test_update_of_unknown_webhook_raises(repository: WebhookRepository) -> None:
    with pytest.raises(WebhookNotFound):
        repository.update(make_webhook())


def test_update_writes_status_and_error(repository: WebhookRepository) -> None:
    webhook = make_webhook()
    repository.add(webhook)
    webhook.change_status(WebhookStatus.REJECTED, error="Ligne sans sku")

    repository.update(webhook)

    found = repository.get(webhook.id)
    assert found is not None
    assert found.status is WebhookStatus.REJECTED
    assert found.error == "Ligne sans sku"


def test_stored_webhook_is_a_copy(repository: WebhookRepository) -> None:
    webhook = make_webhook()
    repository.add(webhook)

    webhook.change_status(WebhookStatus.PROCESSED)  # modifié sans update()

    found = repository.get(webhook.id)
    assert found is not None and found.status is WebhookStatus.RECEIVED


def test_get_all_is_sorted_by_reception(repository: WebhookRepository) -> None:
    repository.add(make_webhook("b", day=3))
    repository.add(make_webhook("a", day=1))
    repository.add(make_webhook("c", day=1))

    assert [w.external_id for w in repository.get_all()] == ["a", "c", "b"]


def test_received_at_round_trip(repository: WebhookRepository) -> None:
    paris = timezone(timedelta(hours=1))
    webhook = make_webhook()
    webhook.received_at = datetime(2026, 12, 1, 11, 30, 15, 123456, tzinfo=paris)
    repository.add(webhook)

    found = repository.get(webhook.id)

    assert found is not None
    assert found.received_at == webhook.received_at  # même instant, à la microseconde
