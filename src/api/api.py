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


def create_app(
    order_service: OrderService | None = None,
    webhook_service: WebhookService | None = None,
) -> FastAPI:
    """Les tests passent leurs propres services ; sinon on assemble selon l'environnement."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    secret = os.environ.get("SHOPIFY_WEBHOOK_SECRET")
    if not secret:
        # Mieux vaut refuser de démarrer que refuser ensuite chaque webhook en 401.
        raise RuntimeError("SHOPIFY_WEBHOOK_SECRET manquant : impossible de vérifier les webhooks")

    pool: ConnectionPool | None = None
    if order_service is None:
        pool = build_pool()
        order_service = OrderService(build_order_repository(pool), build_erp_order_gateway())
    if webhook_service is None:
        # Même stockage que les commandes : Postgres si order_service a ouvert un pool.
        webhook_service = WebhookService(build_webhook_repository(pool))
    logger.info(
        "Stockage : %s | Webhooks : %s | ERP : %s",
        type(order_service.repository).__name__,
        type(webhook_service.repository).__name__,
        type(order_service.erp_order_gateway).__name__,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        """Le pool vit aussi longtemps que l'application : ouvert au démarrage, fermé à l'arrêt."""
        if pool is None:
            yield
            return
        pool.open(wait=True)
        try:
            yield
        finally:
            pool.close()

    app = FastAPI(title="Démo DDD : commandes e-commerce -> ERP", lifespan=lifespan)
    app.state.order_service = order_service
    app.state.webhook_service = webhook_service
    app.state.shopify_webhook_secret = secret
    app.include_router(shopify_webhook.router)
    return app
