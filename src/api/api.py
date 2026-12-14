"""Point d'assemblage : crée l'application et choisit les implémentations.

C'est le SEUL fichier qui CHOISIT les implémentations (stockage, ERP) et lit la configuration.
Lancement : uvicorn api.api:create_app --factory --app-dir src
"""

import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from psycopg_pool import ConnectionPool

from api.services import Services
from api.webhook import shopify_webhook
from business.order.erp_order_gateway import ErpOrderGateway
from business.order.order_repository import OrderRepository
from business.order.order_service import OrderService
from business.webhook.webhook_repository import WebhookRepository
from business.webhook.webhook_service import WebhookService
from infrastructure.business_central.bc_order_gateway import BusinessCentralOrderGateway
from infrastructure.database.order.postgres_order_repository import PostgresOrderRepository
from infrastructure.database.pool import create_pool, database_url
from infrastructure.database.webhook.postgres_webhook_repository import PostgresWebhookRepository
from infrastructure.in_memory.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.in_memory.in_memory_webhook_repository import InMemoryWebhookRepository
from infrastructure.talend.talend_order_gateway import TalendOrderGateway

logger = logging.getLogger(__name__)


def build_erp_order_gateway() -> ErpOrderGateway:
    """Changer d'ERP = changer ERP_TARGET. Le métier ne bouge pas."""
    target = os.environ.get("ERP_TARGET", "talend")
    if target == "talend":
        return TalendOrderGateway()
    if target == "business_central":
        return BusinessCentralOrderGateway()
    raise ValueError(f"ERP_TARGET inconnu : {target!r} (talend ou business_central)")


def build_pool() -> ConnectionPool | None:
    """Pool Postgres si DATABASE_URL est défini ; sinon None (stockage en mémoire)."""
    url = database_url()
    return create_pool(url) if url else None


def build_order_repository(pool: ConnectionPool | None) -> OrderRepository:
    if pool is None:
        return InMemoryOrderRepository()
    return PostgresOrderRepository(pool)


def build_webhook_repository(pool: ConnectionPool | None) -> WebhookRepository:
    if pool is None:
        return InMemoryWebhookRepository()
    return PostgresWebhookRepository(pool)


def build_services(pool: ConnectionPool | None) -> Services:
    """Tous les services, sur le même stockage : Postgres si pool, sinon mémoire."""
    return Services(
        order=OrderService(build_order_repository(pool), build_erp_order_gateway()),
        webhook=WebhookService(build_webhook_repository(pool)),
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Ce qui précède le yield s'exécute au démarrage, ce qui le suit à l'arrêt."""
    pool: ConnectionPool | None = app.state.pool  # rangé par create_app
    if pool is not None:
        pool.open(wait=True)  # base injoignable : l'application refuse de démarrer
    try:
        yield  # l'application tourne et sert les requêtes
    finally:
        if pool is not None:
            pool.close()  # même après une erreur


def create_app(services: Services | None = None) -> FastAPI:
    """Les tests passent leurs propres services ; sinon on assemble selon l'environnement."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    secret = os.environ.get("SHOPIFY_WEBHOOK_SECRET")
    if not secret:
        # Mieux vaut refuser de démarrer que refuser ensuite chaque webhook en 401.
        raise RuntimeError("SHOPIFY_WEBHOOK_SECRET manquant : impossible de vérifier les webhooks")

    # Services fournis (tests) : rien à construire, pas de pool.
    # Sinon : un seul pool, partagé par tous les services.
    pool: ConnectionPool | None = None
    if services is None:
        pool = build_pool()
        services = build_services(pool)
    logger.info(
        "Stockage : %s | Webhooks : %s | ERP : %s",
        type(services.order.repository).__name__,
        type(services.webhook.repository).__name__,
        type(services.order.erp_order_gateway).__name__,
    )

    app = FastAPI(title="Démo DDD : commandes e-commerce -> ERP", lifespan=lifespan)
    app.state.pool = pool  # None si les services ont été fournis : lifespan n'ouvre rien
    app.state.services = services
    app.state.shopify_webhook_secret = secret
    app.include_router(shopify_webhook.router)
    return app
