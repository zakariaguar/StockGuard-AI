"""Run the real identity dependencies with rollback-only MySQL sessions."""
from datetime import date, timedelta
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from src import database as db
from src.api import auth
from src.api.main import app, factory

pytestmark = pytest.mark.mysql


@pytest.fixture
def clients(mysql_engine, tmp_path, monkeypatch):
    from dataclasses import replace
    from src.utils import config
    original = config.get_app_paths()
    monkeypatch.setattr(config, "get_app_paths", lambda: replace(original, models=tmp_path))
    with mysql_engine.connect() as connection:
        transaction = connection.begin()
        sf = sessionmaker(bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint")
        old = app.dependency_overrides.copy()
        app.dependency_overrides[factory] = lambda: sf

        def browser():
            return TestClient(app, base_url="http://testserver/api/v1/", headers={"X-StockGuard-Request": "1"})
        try:
            with browser() as a, browser() as b:
                yield a, b, sf
        finally:
            app.dependency_overrides = old
            transaction.rollback()


def create(client, name):
    login = dict(email=uuid4().hex+"@example.org", password=uuid4().hex)
    body = dict(login, full_name="Owner", store_name=name, currency="MAD", confirmation=login["password"])
    assert client.post("/auth/register", json=body).status_code == 201
    assert client.post("/auth/register", json=body).status_code == 409
    result = client.post("/auth/login", json=login)
    assert result.status_code == 200
    assert all(v in result.headers["set-cookie"].lower() for v in ("httponly", "samesite=strict"))
    assert client.get("/settings").json()["name"] == name
    assert client.get("/settings").json()["currency"] == "MAD"
    assert client.get("/dashboard").json()["count"] == 0
    assert not client.get("/onboarding").json()["last_import"]
    return login


def test_sessions(clients):
    a, b, sf = clients
    for path in ("products", "sales", "inventory", "alerts", "forecasts", "onboarding", "settings",
                 "dashboard", "templates/products", "optimization", "simulation", "translations", "imports"):
        assert b.get("/"+path).status_code == 401
    for path in ("stockouts", "overstock", "replenishment", "optimization", "simulation", "comparison",
                 "explainability", "forecasts", "settings/validate", "imports/products", "alerts/1/resolve"):
        assert b.post("/"+path, json={}).status_code == 401
    login = create(a, "Fresh")
    with sf() as s:
        user = s.scalar(select(db.User).where(db.User.email == login["email"]))
        assert user.password_hash.startswith("$argon2id$")
        assert PasswordHasher().verify(user.password_hash, login["password"])
        assert not s.scalar(select(auth.sessions).where(auth.sessions.c.digest == a.cookies[auth.cookie]))
    assert a.post("/auth/logout", headers={"Origin": "https://example.org"}).status_code == 403
    assert a.post("/auth/logout", headers={"X-StockGuard-Request": ""}).status_code == 403
    old = a.cookies[auth.cookie]
    assert a.post("/auth/logout").status_code == 200
    b.cookies.set(auth.cookie, old)
    assert b.get("/settings").status_code == 401
    assert a.post("/auth/login", json=login).status_code == 200
    with sf.begin() as s:
        s.execute(update(auth.sessions).where(auth.sessions.c.digest == auth.digest(a.cookies[auth.cookie]))
                  .values(expires=auth.now()-timedelta(seconds=1)))
    assert a.get("/settings").status_code == 401
    for i in range(9):
        bad = a.post("/auth/login", json=dict(login, password="wrong"))
        assert bad.status_code == (429 if i == 8 else 401)


def upload(client, kind, raw):
    files = {"file": ("input.csv", raw.encode())}
    path = "/imports/"+kind
    before = client.get("/imports").json()
    preview = client.post(path, files=files).json()
    assert preview["ready"]
    assert client.get("/imports").json() == before
    saved = client.post(path+"?confirm_digest="+preview["digest"], files=files)
    assert saved.status_code == 200
    return saved.json()


def test_merchant_isolation(clients):
    a, b, sf = clients
    login = create(a, "First")
    create(b, "Second")
    sales = "".join(f"TEA,{date(2025,1,1)+timedelta(days=i)},{1+i%7}\n" for i in range(140))
    fixtures = {
        "suppliers": "code,name\nS1,Atlas\n",
        "products": "sku,name,unit_price,purchase_cost,lead_time_days,supplier_code\nTEA,Tea,10,4,1,S1\n",
        "sales": "sku,sale_date,quantity_sold\n"+sales,
        "inventory": "sku,quantity_on_hand,last_counted_at\nTEA,5,2025-05-20\n",
        "purchase_orders": "order_reference,sku,quantity_ordered,unit_cost,order_date,expected_delivery_date,supplier_code\nPO1,TEA,2,4,2025-05-20,2025-05-25,S1\n"
    }
    for kind, data in fixtures.items():
        assert upload(a, kind, data)["inserted_count"] > 0
        assert not upload(a, kind, data)["inserted_count"]
        path = "/"+kind.replace("_","-")
        assert b.get(path+"?details=true").json()["rows"] == []
        assert "TEA" not in b.get(path+"?format=csv").text
    assert a.get("/onboarding").json()["ready"] == 1
    assert not b.get("/onboarding").json()["ready"]
    assert b.get("/products?store_id=1").status_code == 403
    assert b.get("/products",headers={"X-StockGuard-Workspace":"local"}).status_code == 403
    assert b.get("/products",headers={"X-StockGuard-Profile":a.get("/settings").json()["profile"]}).status_code == 401
    assert b.post("/imports/demo?confirm=true").status_code == 403
    assert b.post("/forecasts",json={"confirm":True,"skus":["TEA"]}).status_code == 404
    assert b.post("/forecasts",json={"confirm":True}).status_code == 422
    assert a.post("/forecasts",json={"confirm":True}).json()["count"] == 51
    assert b.get("/forecasts/series?sku=TEA").status_code == 404
    assert b.get("/forecasts").json()["rows"] == []
    before = a.get("/inventory").json()
    for path in ("stockouts","overstock","replenishment"):
        assert a.post("/"+path,json={"record_alerts":True}).json()["summary"]["evaluated"] == 1
        assert b.post("/"+path,json={}).status_code == 422
    alert = a.get("/alerts").json()["rows"][0]
    assert b.post(f"/alerts/{alert['id']}/resolve").status_code == 404
    assert b.get("/alerts").json()["rows"] == []
    plan = a.post("/optimization",json={"budget":350,"persist":True}).json()
    assert plan["spent"] <= 350
    simulation = a.post("/simulation",json={"save_as":"Disruption","scenario":{"demand":30}}).json()
    assert a.get("/inventory").json() == before
    for path, key in (("simulation", simulation["id"]),("optimization",plan["run_id"])):
        assert b.get("/"+path).json() == []
        assert b.get(f"/{path}/{key}?format=csv").status_code in (404,422)
    assert a.post("/explainability",json={"sku":"TEA"}).status_code == 200
    assert b.post("/explainability",json={"sku":"TEA"}).status_code in (404,422)
    assert b.post("/comparison",json={}).status_code == 422
    assert len(a.post("/comparison",json={"policies":["P2","P3"]}).json()["totals"]) == 2
    assert a.post("/auth/logout").status_code == 200
    assert a.post("/auth/login",json=login).status_code == 200
    assert a.get("/products").json()["rows"][0]["sku"] == "TEA"


def test_headers_short_history_and_store_busy(clients, mysql_engine):
    a, b, sf = clients
    login = create(a, "Independent")
    create(b, "Independent too")
    for client, product in ((a, "Mint"), (b, "Coffee")):
        upload(client, "products", f"product_reference,name,unit_price,purchase_cost\n001,{product},12,3")
        row = client.get("/products").json()["rows"][0]
        assert (row["sku"], row["name"]) == ("001", product)
    assert "Coffee" not in a.get("/products?format=csv").text
    assert a.get("/templates/sales?language=fr").content.startswith(b"reference_produit,")
    files = {"file":("stock.csv", b"sku,quantity_on_hand\n001,5")}
    assert a.post("/imports/inventory", files=files).json()["error"]["code"] == "count_date_required"
    upload(a, "inventory", "sku,quantity_on_hand,last_counted_at\n001,5,2025-06-01")
    upload(a, "sales", "sku,sale_date,quantity_sold\n001,2025-06-01,2")
    assert a.post("/forecasts",json={"confirm":True}).status_code == 422
    assert a.get("/forecasts").json()["rows"] == []
    with sf() as s:
        sid = s.scalar(select(db.User.default_store_id).where(db.User.email == login["email"]))
    with mysql_engine.connect() as lock:
        key = "stockguard:store:"+str(sid)
        assert lock.exec_driver_sql("SELECT GET_LOCK(%s,0)",(key,)).scalar()
        try:
            response = a.post("/forecasts",json={"confirm":True})
            assert response.status_code == 409 and response.json()["error"]["code"] == "store_busy"
        finally:
            lock.exec_driver_sql("SELECT RELEASE_LOCK(%s)",(key,))
    assert not b.get("/inventory").json()["rows"]


def test_confidence_boundaries():
    from src.application.merchant import reliability
    assert [reliability(x) for x in (None,0,.19,.20,.499,.5,1)] == [
        "unknown","high","high","medium","medium","low","low"]


def test_bilingual_templates_round_trip():
    from pandas import DataFrame
    from src.application.merchant import ENGLISH_COLUMNS, FRENCH_COLUMNS, import_columns
    from src.preprocessing import IMPORT_SCHEMAS
    for schema in IMPORT_SCHEMAS.values():
        for labels in (ENGLISH_COLUMNS, FRENCH_COLUMNS):
            names = [labels.get(k, k) for k in schema.all_columns]
            assert "sku" not in names
            assert tuple(import_columns(DataFrame(columns=names)).columns) == schema.all_columns
    df = DataFrame({"statut": ["en_attente", "en_transit", "recue", "annulee"]})
    assert list(import_columns(df)["status"]) == ["pending", "in_transit", "received", "cancelled"]
    with pytest.raises(ValueError):
        import_columns(DataFrame(columns=["sku", "reference_produit"]))
