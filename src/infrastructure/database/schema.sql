-- Schéma de la démo. Idempotent : peut être rejoué (docker-compose, tests).

-- Chaque webhook reçu, tel quel : sert au dédoublonnage et permet de rejouer.
CREATE TABLE IF NOT EXISTS webhook_inbox (
    id          UUID PRIMARY KEY,
    external_id TEXT NOT NULL UNIQUE,             -- X-Shopify-Webhook-Id : une ligne par livraison
    payload     TEXT NOT NULL,                    -- corps brut, non modifié
    received_at TIMESTAMPTZ NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('RECEIVED', 'PROCESSED', 'REJECTED')),
    error       TEXT                              -- raison du rejet
);

-- Les commandes, dans NOTRE format.
CREATE TABLE IF NOT EXISTS orders (
    id          UUID PRIMARY KEY,
    external_id TEXT NOT NULL UNIQUE,             -- identifiant sur le site e-commerce
    updated_at  TIMESTAMPTZ NOT NULL,             -- version de la commande côté site
    lines       JSONB NOT NULL                    -- [{product_ref, quantity}]
);

-- État de la transmission à l'ERP : une ligne par commande.
CREATE TABLE IF NOT EXISTS erp_outbox (
    order_id UUID PRIMARY KEY REFERENCES orders (id),
    status   TEXT NOT NULL
             CHECK (status IN ('PENDING', 'SENT_TO_ERP', 'CONFIRMED_BY_ERP', 'FAILED')),
    error    TEXT                                 -- raison du dernier échec
);
