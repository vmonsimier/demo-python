"""Pool de connexions PostgreSQL, partagé par toute l'application."""

import os

from psycopg_pool import ConnectionPool


def database_url() -> str | None:
    """URL lue dans DATABASE_URL (exemple : .env.example). None : pas de base configurée."""
    return os.environ.get("DATABASE_URL") or None


def create_pool(url: str, timeout: float = 30.0) -> ConnectionPool:
    """Pool créé fermé : l'ouvre et le ferme qui l'utilise (lifespan de api.py, tests)."""
    return ConnectionPool(url, min_size=1, max_size=5, timeout=timeout, open=False)
