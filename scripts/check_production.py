"""Verify production routing, cookie attributes and origin checks against rollback-only MySQL."""
import os
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from src.database import create_mysql_engine


def check():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    os.environ.update(DB_NAME="stockguard_ai_test", STOCKGUARD_ENV="local")
    engine = create_mysql_engine()
    assert engine.url.database == "stockguard_ai_test"
    origin = "https://store.invalid"
    os.environ.update(PUBLIC_ORIGIN=origin, STOCKGUARD_ENV="production", DB_NAME="isolated_placeholder",
                      DB_USER="placeholder", DB_HOST="invalid", DB_PASSWORD="placeholder")
    from src.api.web import app
    from src.api.main import factory
    from src.api import auth
    assert auth.production
    with engine.connect() as connection:
        assert connection.exec_driver_sql("select database()").scalar() == "stockguard_ai_test"
        connection.rollback()
        tx = connection.begin()
        sf = sessionmaker(bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint")
        app.dependency_overrides[factory] = lambda: sf
        try:
            with TestClient(app, base_url=origin, headers={"origin": origin, "X-StockGuard-Request": "1"}) as c:
                for route in ("/", "/login", "/data", "/optimization", "/settings", "/simulation", "/forecasts",
                              "/alerts", "/explainability", "/comparison", "/stockouts", "/overstock", "/replenishment"):
                    assert c.get(route).status_code == 200
                for route in ("/.env", "/docs", "/openapi.json", "/models/abc", "/api/v1/fake"):
                    assert c.get(route).status_code == 404
                assert c.get("/api/v1/settings").status_code == 401
                assert c.get("/api/v1/health").json()["local_only"] is False
                assert c.get("/api/v1/health", headers={"host": "unknown.invalid"}).status_code == 400
                data = dict(email=uuid4().hex+"@example.org", password=uuid4().hex)
                body = dict(data, confirmation=data["password"], store_name="Store", full_name="Owner", currency="EUR")
                assert c.post("/api/v1/auth/register", json=body).status_code == 201
                r = c.post("/api/v1/auth/login", json=data)
                assert r.status_code == 200
                assert all(x in r.headers["set-cookie"].lower()
                           for x in ("__host-sg=", "secure", "samesite=strict", "httponly", "path=/"))
                assert "strict-transport-security" in r.headers
                assert c.get("/api/v1/settings").json()["currency"] == "EUR"
                assert c.post("/api/v1/auth/logout", headers={"origin": "https://bad.invalid"}).status_code == 403
                assert c.post("/api/v1/auth/logout").status_code == 200
                print("HTTPS TestClient production configuration OK. Test database only.")
        finally:
            app.dependency_overrides.pop(factory)
            tx.rollback()


if __name__ == "__main__":
    check()
