"""Webhook Shopify : vérifie la signature, écarte les doublons, traduit, délègue au service.

C'est l'adaptateur d'entrée de Shopify : il est normal qu'il connaisse le mapper Shopify.
"""

import base64
import hashlib
import hmac
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from api.services import Services
from business.order.order_service import OrderService
from business.webhook.webhook_service import WebhookService
from infrastructure.shopify.shopify_order_mapper import ShopifyOrderMapper

router = APIRouter()


def get_services(request: Request) -> Services:
    """Les services sont créés une fois dans api.py et rangés dans app.state."""
    services: Services = request.app.state.services
    return services


def get_order_service(services: Annotated[Services, Depends(get_services)]) -> OrderService:
    return services.order


def get_webhook_service(services: Annotated[Services, Depends(get_services)]) -> WebhookService:
    return services.webhook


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
    order_service: Annotated[OrderService, Depends(get_order_service)],
    webhook_service: Annotated[WebhookService, Depends(get_webhook_service)],
    secret: Annotated[str, Depends(get_webhook_secret)],
    x_shopify_hmac_sha256: Annotated[str, Header()] = "",
    x_shopify_webhook_id: Annotated[str, Header()] = "",
) -> dict[str, str]:
    body = await request.body()  # corps BRUT : un JSON réécrit ne correspondrait plus au HMAC
    if not is_valid_signature(body, x_shopify_hmac_sha256, secret):
        raise HTTPException(status_code=401, detail="Signature invalide")

    # Dédoublonnage recommandé par Shopify : un webhook peut être livré plusieurs fois,
    # toujours avec le même X-Shopify-Webhook-Id.
    if not x_shopify_webhook_id:
        raise HTTPException(status_code=400, detail="En-tête X-Shopify-Webhook-Id manquant")
    # errors="replace" : un corps mal encodé est gardé quand même, puis rejeté ci-dessous.
    payload = body.decode(errors="replace")
    webhook = await run_in_threadpool(webhook_service.register, x_shopify_webhook_id, payload)
    if webhook is None:
        return {"status": "DUPLICATE"}  # déjà traité ou rejeté : 200, rien à refaire

    try:
        order = ShopifyOrderMapper().map(json.loads(body))
    except (ValueError, KeyError, TypeError) as error:
        # 200 et non 422 : Shopify renverrait sans fin un webhook qui restera illisible.
        # Il est gardé en REJECTED avec la raison, pour être corrigé et rejoué.
        await run_in_threadpool(webhook_service.mark_rejected, webhook, str(error))
        return {"status": "REJECTED"}

    # Démo : traitement immédiat (dans un thread, l'appel ERP peut être lent).
    # En production : on enregistre seulement le webhook, on répond 200 tout de suite,
    # et un worker (vraie file d'attente) traite les webhooks RECEIVED.
    # Si le service plante (500), le webhook reste RECEIVED : la nouvelle livraison de Shopify
    # est retraitée, et une commande restée PENDING est renvoyée à l'ERP (« au moins une fois »).
    outcome = await run_in_threadpool(order_service.receive, order)
    await run_in_threadpool(webhook_service.mark_processed, webhook)
    return {"status": outcome}
