"""Envoie un faux webhook Shopify « commande », signé, à l'API locale.

    python scripts/send_fake_webhook.py                  # cas nominal
    python scripts/send_fake_webhook.py --twice          # même webhook deux fois : doublon
    python scripts/send_fake_webhook.py --bad-signature  # signature fausse : 401

Le secret est lu dans SHOPIFY_WEBHOOK_SECRET, le même que celui de l'API.
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
from datetime import UTC, datetime
from uuid import uuid4

import httpx


def build_payload() -> dict[str, object]:
    """Commande Shopify minimale (les champs que notre mapper lit)."""
    return {
        "id": 5_800_000_001_001,
        "name": "#1001",
        "email": "Client@Example.com",
        "updated_at": datetime.now(UTC).isoformat(),  # nouvelle version à chaque lancement
        "line_items": [
            {"sku": "gien-assiette-27", "quantity": 6, "price": "42.00"},
            {"sku": "lelievre-coussin-45", "quantity": 2, "price": "89.00"},
        ],
    }


def sign(body: bytes, secret: str) -> str:
    return base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8000/webhooks/shopify/orders")
    parser.add_argument("--twice", action="store_true", help="envoie deux fois le même webhook")
    parser.add_argument("--bad-signature", action="store_true", help="signature invalide")
    args = parser.parse_args()

    secret = os.environ.get("SHOPIFY_WEBHOOK_SECRET")
    if not secret:
        sys.exit("Définir SHOPIFY_WEBHOOK_SECRET (le même que celui de l'API).")

    body = json.dumps(build_payload()).encode()
    headers = {
        "Content-Type": "application/json",
        "X-Shopify-Webhook-Id": str(uuid4()),  # identique pour les deux envois de --twice
        "X-Shopify-Hmac-Sha256": "signature-invalide" if args.bad_signature else sign(body, secret),
    }
    for attempt in range(2 if args.twice else 1):
        response = httpx.post(args.url, content=body, headers=headers)
        print(f"Envoi {attempt + 1} : {response.status_code} {response.text}")


if __name__ == "__main__":
    main()
