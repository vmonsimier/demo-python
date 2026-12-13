# Démo : Repository Pattern

Commandes (`Order`) avec FastAPI, psycopg 3 et du SQL écrit à la main.

- `src/base/` : classes de base (`BaseEntity`, `BaseMapper`, `BaseRepository`, `BaseService`).
- `src/business/order/` : le métier. N'importe ni FastAPI ni psycopg.
- `src/infrastructure/` : implémentations de `OrderRepository` (mémoire, PostgreSQL).
- `src/api.py` : FastAPI, injecte la version PostgreSQL.

## Lancer

```bash
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt

docker compose up -d               # PostgreSQL + sql/schema.sql
pytest                             # tests PostgreSQL ignorés si la base est absente
ruff check . && mypy

uvicorn api:app --app-dir src --reload
```

Base par défaut : `postgresql://demo:demo@localhost:5432/orders` (surchargeable via `DATABASE_URL`).
