"""Webhook Shopify : vérifie la signature, lit l'identifiant de livraison, délègue au service."""

import base64
import hashlib
import hmac
import json
import os
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from business.order.order_service import OrderService
from infrastructure.shopify.shopify_order_mapper import ShopifyOrderMapper

router = APIRouter()
mapper = ShopifyOrderMapper()


def get_order_service(request: Request) -> OrderService:
    """Le service est créé une fois dans api.py et rangé dans app.state."""
    service: OrderService = request.app.state.order_service
    return service


def is_valid_signature(body: bytes, signature: str, secret: str) -> bool:
    """Shopify signe le corps brut : HMAC-SHA256 avec le secret, encodé en base64."""
    digest = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, signature)  # temps constant : pas d'attaque par timing


@router.post("/webhooks/shopify/orders")
async def receive_shopify_order(
    request: Request,
    service: Annotated[OrderService, Depends(get_order_service)],
    x_shopify_webhook_id: Annotated[str, Header()],
    x_shopify_hmac_sha256: Annotated[str, Header()] = "",
) -> dict[str, str]:
    body = await request.body()  # corps BRUT : un JSON réécrit ne correspondrait plus au HMAC
    secret = os.environ.get("SHOPIFY_WEBHOOK_SECRET", "")
    if not secret or not is_valid_signature(body, x_shopify_hmac_sha256, secret):
        raise HTTPException(status_code=401, detail="Signature invalide")

    try:
        order = mapper.map(json.loads(body))
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(status_code=422, detail=f"Commande illisible : {error}") from error

    # Démo : traitement immédiat (dans un thread, l'appel ERP peut être lent).
    # En production : on écrit seulement dans webhook_inbox, on répond 200 tout de suite,
    # et un worker (vraie file d'attente) appelle le service.
    outcome = await run_in_threadpool(service.receive, order, x_shopify_webhook_id, body.decode())
    return {"status": outcome}
