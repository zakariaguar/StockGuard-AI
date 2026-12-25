"""Provision an empty merchant schema, or upgrade the isolated test database."""
import os

from sqlalchemy import inspect, select

from src.api.auth import metadata, production
from src.database import Base, Store, create_mysql_engine


def migrate():
    if production and any(not os.getenv(k, "").strip() for k in ("DB_NAME", "DB_USER", "DB_HOST", "DB_PASSWORD")):
        raise RuntimeError("Missing hosted MySQL credentials")
    engine = create_mysql_engine()
    name = (engine.url.database or '').strip().casefold()
    if name == "stockguard_ai" or (not production and name != "stockguard_ai_test"):
        raise RuntimeError("Refusing to migrate the historical database")
    if production and (not os.environ.get("DB_NAME") or name == "stockguard_ai_test"):
        raise RuntimeError("A dedicated database is required")
    if production and inspect(engine).has_table("stores"):
        with engine.connect() as conn:
            if conn.scalar(select(Store.id).where(Store.is_demo.is_(True)).limit(1)):
                raise RuntimeError("Demo stores are forbidden in production")
    Base.metadata.create_all(engine)
    metadata.create_all(engine)
    engine.dispose()


if __name__ == "__main__":
    migrate()
    print("Merchant schema ready")
