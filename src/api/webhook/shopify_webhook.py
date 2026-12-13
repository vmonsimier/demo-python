"""Webhook Shopify : vérifie la signature, traduit la commande, délègue au service.

C'est l'adaptateur d'entrée de Shopify : il est normal qu'il connaisse le mapper Shopify.
"""

import base64
import hashlib
import hmac
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from business.order.order_service import OrderService
from infrastructure.shopify.shopify_order_mapper import ShopifyOrderMapper

router = APIRouter()


def get_order_service(request: Request) -> OrderService:
    """Le service est créé une fois dans api.py et rangé dans app.state."""
    service: OrderService = request.app.state.order_service
    return service


def get_webhook_secret(request: Request) -> str:
    """Le secret est lu et vérifié une fois, au démarrage, dans api.py."""
    secret: str = request.app.state.shopify_webhook_secret
    return secret


def is_valid_signature(body: bytes, signature: str, secret: str) -> bool:
    """Shopify signe le corps brut : HMAC-SHA256 avec le secret, encodé en base64."""
    digest = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature)  # temps constant : pas d'attaque par timing


@router.post("/webhooks/shopify/orders")
async def receive_shopify_order(
    request: Request,
    service: Annotated[OrderService, Depends(get_order_service)],
    secret: Annotated[str, Depends(get_webhook_secret)],
    mapper: Annotated[ShopifyOrderMapper, Depends(ShopifyOrderMapper)],
    x_shopify_hmac_sha256: Annotated[str, Header()] = "",
) -> dict[str, str]:
    body = await request.body()  # corps BRUT : un JSON réécrit ne correspondrait plus au HMAC
    if not is_valid_signature(body, x_shopify_hmac_sha256, secret):
        raise HTTPException(status_code=401, detail="Signature invalide")

    # Piste : dédoublonnage par X-Shopify-Webhook-Id (table webhook_inbox).
    # Aujourd'hui, une seconde livraison est arrêtée par la règle de version (OUTDATED).

    try:
        order = mapper.map(json.loads(body))
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(status_code=422, detail=f"Commande illisible : {error}") from error

    # Démo : traitement immédiat (dans un thread, l'appel ERP peut être lent).
    # En production : on écrit seulement dans webhook_inbox, on répond 200 tout de suite,
    # et un worker (vraie file d'attente) appelle le service.
    outcome = await run_in_threadpool(service.receive, order)
    return {"status": outcome}
