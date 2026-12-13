"""Point d'assemblage : crée l'application et choisit les implémentations.

C'est le SEUL fichier qui connaît à la fois le métier et l'infrastructure.
Lancement : uvicorn api.api:create_app --factory --app-dir src
"""

import logging
import os

from fastapi import FastAPI

from api.webhook import shopify_webhook
from business.order.erp_order_gateway import ErpOrderGateway
from business.order.order_repository import OrderRepository
from business.order.order_service import OrderService
from infrastructure.business_central.bc_order_gateway import BusinessCentralOrderGateway
from infrastructure.database.database import create_pool
from infrastructure.database.in_memory_order_repository import InMemoryOrderRepository
from infrastructure.database.postgres_order_repository import PostgresOrderRepository
from infrastructure.talend.talend_order_gateway import TalendOrderGateway

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def build_erp_order_gateway() -> ErpOrderGateway:
    """Changer d'ERP = changer ERP_TARGET. Le métier ne bouge pas."""
    target = os.environ.get("ERP_TARGET", "talend")
    if target == "talend":
        return TalendOrderGateway()
    if target == "business_central":
        return BusinessCentralOrderGateway()
    raise ValueError(f"ERP_TARGET inconnu : {target!r} (talend ou business_central)")


def build_order_repository() -> OrderRepository:
    """Postgres si DATABASE_URL est défini, sinon stockage en mémoire."""
    url = os.environ.get("DATABASE_URL")
    if url:
        return PostgresOrderRepository(create_pool(url))
    return InMemoryOrderRepository()


def create_app(order_service: OrderService | None = None) -> FastAPI:
    """Les tests passent leur propre service ; sinon on assemble selon l'environnement."""
    if order_service is None:
        order_service = OrderService(build_order_repository(), build_erp_order_gateway())
    logger.info(
        "Stockage : %s | ERP : %s",
        type(order_service.repository).__name__,
        type(order_service.erp_order_gateway).__name__,
    )
    app = FastAPI(title="Démo DDD : commandes e-commerce -> ERP")
    app.state.order_service = order_service
    app.include_router(shopify_webhook.router)
    return app
