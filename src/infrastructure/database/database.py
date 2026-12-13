"""Connexion PostgreSQL : URL par défaut et pool de connexions partagé."""

import os

from psycopg_pool import ConnectionPool

DEFAULT_DATABASE_URL = "postgresql://demo:demo@localhost:5432/orders"  # celle du docker-compose


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def create_pool(url: str, timeout: float = 30.0) -> ConnectionPool:
    """Pool partagé par toute l'application : une connexion par requête, rendue après usage."""
    return ConnectionPool(url, min_size=1, max_size=5, timeout=timeout, open=True)
