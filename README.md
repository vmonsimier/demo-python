# Démo DDD : commandes e-commerce -> ERP

Squelette de démonstration, pas un produit. Il montre comment brancher un site e-commerce
(Shopify pris comme exemple) sur un ERP qui change (AS/400 alimenté par Talend aujourd'hui,
une partie des données sur Business Central demain) **sans toucher au métier**.

## Le flux

```
 Shopify                         NOTRE SERVICE                                  ERP
 ───────                         ─────────────                                  ───
 webhook  ──POST──▶  api/webhook/shopify_webhook.py
 (signé)             1. vérifie la signature HMAC        ──▶ 401 si invalide
                              │
                              ▼
                     business/webhook/webhook_service.py
                     2. webhook déjà traité ?            ──▶ DUPLICATE (X-Shopify-Webhook-Id)
                        sinon enregistré RECEIVED         (webhook_inbox, corps brut)
                              │
                     3. ShopifyOrderMapper : JSON ──▶ OrderEntity
                        illisible ?                       ──▶ REJECTED + raison (200)
                              │
                              ▼
                     business/order/order_service.py
                     4. version plus ancienne, ou même    ──▶ OUTDATED  (ignorée)
                        version déjà transmise ?
                     5. OrderRepository.add/update()      (mémoire ou Postgres)
                     6. ErpOrderGateway.send()  ─────────────┬──▶ TalendOrderGateway ──▶ outbox ──▶ AS/400
                              │                              └──▶ BusinessCentralOrderGateway ──▶ API BC
                     7. SENT_TO_ERP, ou FAILED + raison
                     8. webhook marqué PROCESSED

 Stock :  ErpStockGateway.read_stock() − commandes non confirmées ──▶ EcommerceStockGateway.publish_stock()
```

Les règles du métier sont dans `business/`, qui n'importe ni FastAPI, ni psycopg, ni l'infrastructure.
Le choix des implémentations se fait **uniquement** dans `api/api.py` :

| Variable                 | Valeurs                                 | Effet                                   |
|--------------------------|-----------------------------------------|-----------------------------------------|
| `ERP_TARGET`             | `talend` (défaut), `business_central`   | connecteur ERP utilisé                  |
| `DATABASE_URL`           | URL PostgreSQL, ou absente              | Postgres, sinon stockage en mémoire     |
| `SHOPIFY_WEBHOOK_SECRET` | secret du webhook (obligatoire)         | sans lui, l'API refuse de démarrer      |

## Arborescence

```
src/api/             entrée : app FastAPI (assemblage, Services), webhook
src/base/            contrats communs (entité, repository, gateway, mapper, service)
src/shared/          exceptions métier, levées par les entités et les repositories
src/business/        le métier : entités, interfaces (Protocol), services
src/infrastructure/  implémentations : database (Postgres + schema.sql), in_memory, shopify,
                     talend, business_central
tests/unit/          métier et mappers, sans base
tests/contract/      contrats OrderRepository et WebhookRepository, joués sur la mémoire ET sur Postgres
scripts/             faux webhook Shopify signé
```

Convention : `repository` = stockage de NOS données ; `gateway` = système externe avec lequel
on échange. Interfaces dans `business/`, implémentations `<techno>_<concept>_<suffixe>.py`.

## Réel, simulé, piste

| Statut      | Quoi |
|-------------|------|
| **Réel**    | entité et transitions de statut, `OrderService` (versions, livraisons simultanées, erreurs ERP), calcul du stock à publier, webhook (signature HMAC, dédoublonnage par `WebhookService`, webhooks illisibles gardés), mapper Shopify, mapper + gateway Talend (outbox en mémoire), repositories mémoire et Postgres, schéma SQL |
| **Simulé**  | `BusinessCentralOrderGateway` (journalise l'appel HTTP au lieu de le faire) |
| **Piste**   | stock : les ports `ErpStockGateway` et `EcommerceStockGateway` existent, sans implémentation ; réconciliation avec Shopify |

## Lancer

```bash
uv sync                                    # crée .venv avec les dépendances + le groupe dev
uv run pytest                              # tests Postgres ignorés sans DATABASE_URL
uv run ruff check . && uv run mypy

docker compose up -d                       # optionnel : PostgreSQL + schema.sql
$env:DATABASE_URL = "postgresql://demo:demo@localhost:5433/orders"   # voir .env.example
```

Démo (PowerShell ; en bash : `export VAR=...`) :

```powershell
$env:SHOPIFY_WEBHOOK_SECRET = "demo-secret"
uv run uvicorn api.api:create_app --factory --app-dir src           # terminal 1

$env:SHOPIFY_WEBHOOK_SECRET = "demo-secret"                          # terminal 2
uv run python scripts/send_fake_webhook.py                 # 200 SENT_TO_ERP
uv run python scripts/send_fake_webhook.py --twice         # 2e envoi : DUPLICATE (même webhook)
uv run python scripts/send_fake_webhook.py --bad-signature # 401

$env:ERP_TARGET = "business_central"                                 # terminal 1, relancer
uv run uvicorn api.api:create_app --factory --app-dir src
```

Avant une démo sur Postgres (les tests laissent des données dans les tables) :

```bash
psql "$DATABASE_URL" -c "TRUNCATE webhook_inbox, erp_outbox, orders;"
```

## Limites

- Le webhook traite la commande **pendant** la requête. Si l'ERP est lent, Shopify attend
  (il abandonne au bout de 5 s et renvoie le webhook).
- La date `updated_at` vient de Shopify : deux versions avec la même date sont considérées identiques.
- Envoi **« au moins une fois »** : une commande encore `PENDING` dans la même version est renvoyée
  à l'ERP. C'est ce qui rattrape un plantage entre l'enregistrement et l'appel à l'ERP, mais deux
  livraisons simultanées du même webhook, ou un renvoi de Shopify pendant un appel ERP lent
  (plus de 5 s), peuvent l'envoyer deux fois : l'ERP doit ignorer une référence déjà reçue
  (prochaine étape 6).
- Aucune commande ne passe à `CONFIRMED_BY_ERP` : le flux retour (lecture des confirmations
  Talend) reste à écrire. En attendant, le calcul du stock retire toutes les commandes reçues.
- Les webhooks `REJECTED` sont gardés avec leur raison, mais personne ne les rejoue : la reprise
  reste à écrire (la transition `REJECTED -> RECEIVED` est déjà prévue dans l'entité).
- `webhook_inbox` n'est jamais purgée.
- Une commande mise à jour est renvoyée à l'ERP en entier : c'est à l'ERP de gérer la mise à jour.
- Les commandes `FAILED` ne sont rejouées par personne : la reprise reste à écrire (la transition
  `FAILED -> PENDING` est déjà prévue dans l'entité).
- Pas d'authentification hors webhook, pas de métriques.

## Prochaines étapes

1. **Flux stock réel** : implémenter les deux ports stock (lecture de l'export Talend, publication GraphQL Shopify), lancer `StockService` à intervalles réguliers.
2. **Réconciliation** : un port `EcommerceOrderGateway` pour relire les commandes Shopify, et comparer régulièrement Shopify, notre base et l'ERP pour rattraper un webhook perdu.
3. **Vraie file d'attente** : le webhook s'arrête à l'enregistrement `RECEIVED` et répond 200 ; un worker traite les webhooks `RECEIVED`, avec reprise des commandes `FAILED` et des webhooks `REJECTED` (transitions déjà prévues).
4. **Dashboard sur Postgres** : commandes par statut, `FAILED` avec leur `error`, délais d'envoi.
5. **Disponibilité** : plusieurs instances derrière Docker Swarm. Le dédoublonnage tient, car il repose sur la contrainte UNIQUE de `webhook_inbox`.
6. **Dédoublonnage côté AS/400** : clé unique sur la référence de commande, pour qu'un double envoi ne crée jamais deux commandes.
