-- Schéma de la démo. Idempotent : peut être rejoué (docker-compose, tests).

-- Chaque webhook reçu, tel quel : sert au dédoublonnage et permet de rejouer.
CREATE TABLE IF NOT EXISTS webhook_inbox (
    webhook_id  TEXT PRIMARY KEY,                 -- X-Shopify-Webhook-Id, donc UNIQUE
    payload     TEXT NOT NULL,                    -- corps brut, non modifié
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Les commandes, dans NOTRE format.
CREATE TABLE IF NOT EXISTS orders (
    id          UUID PRIMARY KEY,
    external_id TEXT NOT NULL UNIQUE,             -- identifiant sur le site e-commerce
    number      TEXT NOT NULL,
    email       TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL,             -- version de la commande côté site
    lines       JSONB NOT NULL                    -- [{sku, quantity, unit_price}]
);

-- État de la transmission à l'ERP : une ligne par commande.
CREATE TABLE IF NOT EXISTS erp_outbox (
    order_id         UUID PRIMARY KEY REFERENCES orders (id),
    status           TEXT NOT NULL
                     CHECK (status IN ('PENDING', 'SENT_TO_ERP', 'CONFIRMED_BY_ERP', 'FAILED')),
    attempts         INTEGER NOT NULL DEFAULT 0,
    last_error       TEXT,
    erp_order_number TEXT                         -- numéro attribué par l'ERP une fois confirmée
);
