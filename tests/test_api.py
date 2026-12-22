"""Contracts tested inside a rollback-only transaction on stockguard_ai_test."""
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

import src.database as db
from src.application.services import overview
from src.inventory.projection import Policy
from src.api.main import app, store_code
from fastapi.testclient import TestClient


@pytest.fixture
def workspace(mysql_engine):
    with mysql_engine.connect() as conn:
        tx = conn.begin()
        sf = sessionmaker(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
        try:
            with sf.begin() as s:
                demo = s.scalar(select(db.Store).where(db.Store.code == db.DEMO_STORE_CODE))
                blank = db.Store(code="UX-EMPTY-TEST", name="Blank shop", is_demo=False)
                s.add(blank)
                s.flush()
                ids = demo.id, blank.id
            yield sf, *ids
        finally:
            tx.rollback()


@pytest.fixture
def client(workspace, api_client):
    return api_client(workspace[0], db.DEMO_STORE_CODE)


pytestmark = pytest.mark.mysql


def test_overview(workspace):
    sf,sid,empty = workspace
    with sf() as s:
        data = overview(s,s.get(db.Store,sid),30,Policy())
        assert data["count"] == len(data["valid"]) == 35
        assert sum(data["future"].values()) == pytest.approx(63009.73,abs=.02)
        assert sum(r["excess"]>0 for r in data["valid"]) == 9
        assert sum(r["order_qty"] for r in data["valid"]) == 8656
        blank = overview(s,s.get(db.Store,empty),30,Policy())
        assert blank["value"] is blank["plan"] is None
        assert not blank["future"]

@pytest.mark.parametrize("path", ["products", "suppliers", "inventory", "sales", "purchase-orders", "forecasts",
                                  "alerts", "settings", "dashboard", "imports", "optimization", "simulation"])
def test_reads(client, path):
    response = client.get("/"+path)
    assert response.status_code == 200
    if path == "dashboard":
        assert response.json()["count"] == 35
    if path == "sales":
        assert len(response.json()["rows"]) == 100 and response.json()["has_more"]


@pytest.mark.parametrize("path", ["stockouts", "overstock", "replenishment"])
def test_trajectories(client, path):
    data = client.post("/"+path, json={}).json()
    assert len(data["paths"]) == len(data["rows"]) == 35
    assert sorted(data["views"][path]) == sorted(data["paths"])
    for row in data["rows"]:
        for day in data["paths"][row["sku"]]:
            qty = float(day["remaining"])
            expected = "empty" if qty == 0 else "low" if qty < row["safety"] else "covered"
            assert day["daily_state"] == expected
    assert all(len(series)==30 for series in data["paths"].values())
    assert sum(r["order_qty"] for r in data["rows"]) == 8656
    assert sum(r["excess"]>0 for r in data["rows"]) == 9
    assert "projected" in client.post("/"+path+"?format=csv", json={}).text


def test_preferences_are_store_scoped(client):
    settings = client.get("/settings").json()
    assert client.post("/settings/validate", json=settings["defaults"]).json() == settings["defaults"]
    for invalid in ({"critical": 8, "warning": 2}, {"high": 4, "severe": 3}):
        assert client.post("/settings/validate", json=invalid).status_code == 422
    assert client.get("/settings").json()["profile"] == settings["profile"]
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    assert client.get("/settings").json()["profile"] != settings["profile"]


def test_switch_store(client):
    assert client.get("/dashboard").json()["count"] == 35
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    assert client.get("/dashboard").json()["count"] == 0
    assert client.get("/alerts").json()["rows"] == []
    for kind in ("products","suppliers","purchase_orders","inventory","sales"):
        assert client.get("/templates/"+kind).content
    app.dependency_overrides[store_code] = lambda: "UNKNOWN-STORE"
    assert client.get("/dashboard").status_code == 404


def test_alert_resolution(client, workspace):
    sf,sid,empty = workspace
    with sf.begin() as s:
        p = s.scalar(select(db.Product).where(db.Product.store_id==sid))
        alert = db.Alert(store_id=sid,product_id=p.id,alert_type="stockout",severity="Critique",explanation="{}")
        s.add(alert)
        s.flush()
        aid = alert.id
    url = f"/alerts/{aid}/resolve"
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    assert client.post(url).status_code == 404
    app.dependency_overrides[store_code] = lambda: db.DEMO_STORE_CODE
    assert client.post(url).status_code == 200
    with sf() as s:
        assert s.get(db.Alert,aid).is_resolved


def test_alert_pages_and_scope(client, workspace):
    sf, sid, _ = workspace
    with sf.begin() as s:
        p = s.scalar(select(db.Product).where(db.Product.store_id == sid))
        a = db.Alert(store_id=sid, product_id=p.id, alert_type="stockout", severity="Critique",
                     explanation='{"reason":"test"}')
        s.add(a)
        s.flush()
    url = f"/alerts?details=true&sku={p.sku}"
    full = client.get(url).json()["rows"]
    first = client.get(url+"&limit=1").json()
    assert first["rows"][0]["reason"] == "test"
    assert first["rows"][0]["sku"] == p.sku
    assert first["summary"]["open"] == sum(not row["is_resolved"] for row in full)
    assert client.post(f"/alerts/{a.id}/resolve").status_code == 200
    after = client.get(url+"&limit=1").json()["summary"]
    assert after["resolved"] == first["summary"]["resolved"] + 1
    assert after["open"] == sum(after["levels"].values()) == first["summary"]["open"] - 1
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    assert client.get(url).json()["summary"] == {"open": 0, "resolved": 0, "levels": {}}


def test_catalogue_details(client):
    products = client.get("/products?details=true").json()["rows"]
    for product in products:
        inventory = client.get("/inventory?details=true&sku="+product["sku"]).json()["rows"][0]
        assert inventory["product"] == product["name"]
        assert inventory["available"] == product["available"]
    order = client.get("/purchase-orders?details=true&limit=1").json()["rows"][0]
    assert order["supplier"] and order["sku"] in {p["sku"] for p in products}
    assert "supplier" not in client.get("/products?limit=1").json()["rows"][0]


def test_guided_upload(client, workspace):
    sf, demo, empty = workspace
    files = {"file": ("stock.csv", b"sku,name,unit_price,purchase_cost\nLOCALUX,Local Tea,10,4\n")}
    url = "/imports/products"
    preview = client.post(url, files=files).json()
    assert not preview["ready"]
    assert client.post(url+"?confirm_digest="+preview["digest"],files=files).status_code == 403
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    assert client.post(url+"?confirm_digest="+preview["digest"],files=files).status_code == 409
    result = client.post(url, files=files).json()
    assert result["ready"] and result["preview"]
    saved = client.post(url+"?confirm_digest="+result["digest"],files=files)
    assert saved.json()["inserted_count"] == 1
    with sf() as s:
        assert list(s.scalars(select(db.Product.store_id).where(db.Product.sku=="LOCALUX"))) == [empty]
    for day, expected in [("2025-01-08", "2025-01-08"), ("2025-01-12", "2025-01-12"), ("", "2025-01-12")]:
        counts = {"file": ("count.csv", f"sku,quantity_on_hand,last_counted_at\nLOCALUX,5,{day}\n".encode())}
        digest = client.post("/imports/inventory", files=counts).json()["digest"]
        assert client.post("/imports/inventory?confirm_digest="+digest, files=counts).status_code == 200
        assert client.get("/inventory").json()["rows"][0]["last_counted_at"].startswith(expected)
    bad = client.post(url,files={"file":("invalid.csv",b"sku\nA\n")}).json()
    assert not bad["ready"] and bad["report"]["missing_columns"]


def test_settings_and_origin(client):
    assert client.post("/settings/validate",json={"horizon":14}).json()["horizon"] == 14
    assert client.post("/settings/validate",json={"weights":[5,1,1]}).status_code == 422
    assert client.get("/settings").json()["languages"] == ["fr","en"]
    assert client.get("/products?store_id=2").status_code == 403
    assert client.post("/simulation",json={"store_id":2}).status_code == 422
    assert client.get("/health",headers={"Origin":"https://example.org"}).status_code == 403
    origin = "http://127.0.0.1:5173"
    assert client.get("/health",headers={"Origin":origin}).headers["access-control-allow-origin"] == origin


def test_history_and_scope(client):
    plan = client.post("/optimization",json={"persist":True}).json()
    assert plan["spent"] <= plan["initial"]
    url = "/optimization/"+plan["run_id"]
    assert client.get(url).json()["rows"] == plan["rows"]
    sim = client.post("/simulation",json={"save_as":"API","scenario":{"budget":-20}}).json()
    other = "/simulation/"+str(sim["id"])
    saved = client.get(other).json()["C"]
    assert saved["metrics"] == sim["C"]["metrics"]
    assert len(saved["rows"]) == len(sim["C"]["rows"])
    for actual, expected in zip(saved["rows"], sim["C"]["rows"], strict=True):
        assert actual.keys() == expected.keys()
        for k, v in expected.items():
            assert actual[k] == (pytest.approx(v, rel=1e-12, abs=1e-12) if isinstance(v, float) else v)
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    for endpoint in [url,other]:
        assert client.get(endpoint).status_code == 422


def test_series(client):
    url = "/forecasts/series?sku=22178"
    series = client.get(url).json()
    chart = series["chart"]
    assert chart["first"] == series["rows"][0]["target_date"]
    assert chart["dates"] == sorted(set(chart["dates"]))
    assert chart["observed"][-30:] == [None]*30
    assert chart["predicted"][-30:] == [r["predicted_qty"] for r in series["rows"]]
    assert client.get(url+"&wape=0").status_code == 422
    assert len(series["rows"]) == 30 and len(series["observed"]) == 90
    assert set(series["totals"]) == {"7","14","30"}
    assert "target_date" in client.get(url+"&format=csv").text
    assert client.get(url+"&run_id=unknown").status_code == 404


def test_safe_csv():
    from src.api.output import output
    data = output({"rows":[{"name":"=SUM(A1)"}]}, "csv").body.decode("utf-8-sig")
    assert "'=SUM(A1)" in data


def test_api_validation(client):
    assert client.get("/dashboard?horizon=8").status_code == 422
    assert client.post("/forecasts", json={}).status_code == 422
    assert client.post("/simulation", json={"scenario":{"delay":-1}}).status_code == 422
    assert client.post("/optimization", json={"weights":[100,100,100]}).status_code == 422
    assert client.post("/imports/demo").status_code == 403


@pytest.mark.parametrize("days", [7,14,30])
def test_decision_data(client, days):
    dashboard = client.get(f"/dashboard?horizon={days}").json()
    rows = dashboard["valid"]
    metrics = dashboard["metrics"]
    groups = dashboard["overview_groups"]
    assert all(len(group) == metrics[key] for key, group in groups.items())
    assert not set(groups["normal"]).intersection(groups["at_risk"])
    assert dashboard["chart"]["predicted"][-days:] == list(dashboard["future"].values())
    assert sum(float(r["demand"]) for r in rows) == pytest.approx(metrics["demand"])
    assert float(metrics["capital"]) == pytest.approx(sum(float(r["capital"]) for r in rows))
    assert metrics["below_safety"] == sum(r["available"] < r["safety"] for r in rows)
    assert metrics["normal"] + metrics["at_risk"] == len(rows)
    assert set(dashboard["queue"]) == {r["sku"] for r in rows if r["risk"] != "Normal" or r["order_qty"]}
    assert metrics["order_units"] == sum(r["order_qty"] or 0 for r in rows)


def test_scenario_presets(client):
    presets = client.get("/settings").json()["presets"]
    assert len(presets) == 7
    before = client.get("/simulation").json()
    result = client.post("/simulation", json={"scenario":presets["E6"], "factors":["budget"]}).json()
    assert result["sensitivity"]["budget"]
    assert not result["B"]["feasible"] and result["C"]["feasible"]
    assert result["gaps"]["C-B"]["service"]["points"] < 0
    assert before == client.get("/simulation").json()


def test_available_inventory(client):
    rows = client.get("/inventory").json()["rows"]
    assert rows
    for row in rows:
        assert row["available"] == row["quantity_on_hand"] - row["quantity_reserved"]


def test_portfolio_summary(client):
    data = client.post("/replenishment", json={}).json()
    m = data["summary"]
    assert (m["evaluated"], m["risk"], m["below"], m["excess_count"], m["quantity"]) == (35,18,8,9,8656)
    assert m["urgent"] == sum(bool(r["order_qty"] and r["order_date"] == r["origin"]) for r in data["rows"])
    assert float(m["cost"]) == pytest.approx(sum(float(r["cost"]) for r in data["rows"]))
    row = data["rows"][0]
    assert float(row["daily_mean"]) * 30 == pytest.approx(float(row["demand"]))
    limited = client.post("/overstock", json={"skus":[row["sku"]], "cover":5}).json()
    assert limited["summary"]["evaluated"] == 1
    assert limited["rows"][0]["policy"]["cover_days"] == 5
    empty = client.post("/stockouts", json={"search":"missing-sku-999"}).json()
    assert empty["summary"]["lost"] is None


def test_comparison_gaps_use_same_window(client):
    data = client.post("/comparison", json={"policies":["P2","P1"]}).json()
    assert data["reference"] == "P2"
    first, second = data["totals"]
    gaps = data["gaps"][first["origin"]]
    assert gaps["P2"]["service"]["points"] == 0
    assert float(gaps["P1"]["spent"]["delta"]) == pytest.approx(second["spent"] - first["spent"])
    assert float(gaps["P1"]["spent"]["relative"]) == pytest.approx(100*(second["spent"]/first["spent"]-1))


def test_import_workspace_and_dependencies(client, workspace, monkeypatch):
    from src.api import workspaces
    monkeypatch.setattr(workspaces, "LOCAL_CODE", "UX-EMPTY-TEST")
    local = {"X-StockGuard-Workspace": "local"}
    assert client.get("/settings").json()["import_workspace"]
    assert not client.get("/settings", headers=local).json()["demo"]
    assert client.get("/settings", headers={"X-StockGuard-Workspace":"other"}).status_code == 403
    assert client.get("/products", headers=local).json()["rows"] == []
    assert client.post("/imports/demo?confirm=true", headers=local).status_code == 403
    for kind, raw, needed in [
        ("products", "sku,name,unit_price,purchase_cost,supplier_code\nA,Exam,10,4,S01", {"suppliers":["S01"]}),
        ("sales", "sku,sale_date,quantity_sold\n22178,2025-01-02,2", {"products":["22178"]}),
        ("inventory", "sku,quantity_on_hand\n22178,5", {"products":["22178"]}),
        ("purchase_orders", "order_reference,sku,quantity_ordered,unit_cost,order_date,expected_delivery_date,supplier_code\nPO,A,4,5,2025-01-01,2025-01-06,S01",
         {"products":["A"],"suppliers":["S01"]}),
    ]:
        files = {"file": ("data.csv", raw.encode())}
        path = "/imports/"+kind
        preview = client.post(path, files=files, headers=local).json()
        assert not preview["ready"] and preview["missing"] == needed
        res = client.post(path+"?confirm_digest="+preview["digest"], files=files, headers=local)
        assert res.status_code == 409 and res.json()["error"]["code"] == "missing_dependencies"
    assert not client.get("/imports", headers=local).json()["rows"]
    app.dependency_overrides[store_code] = lambda: "UX-EMPTY-TEST"
    assert client.get("/settings", headers=local).status_code == 403


def test_import_summary_and_scope(client, monkeypatch):
    from src.api import workspaces
    monkeypatch.setattr(workspaces, "LOCAL_CODE", "UX-EMPTY-TEST")
    local = {"X-StockGuard-Workspace": "local"}
    files = {"file": ("suppliers.csv", b"code,name\nS01,First\nS01,Duplicate\nS02,\n")}
    path = "/imports/suppliers"
    preview = client.post(path, files=files, headers=local).json()
    assert preview["ready"] and preview["report"]["duplicates_removed"] == 1
    assert not client.get("/suppliers", headers=local).json()["rows"]
    assert not client.get("/imports", headers=local).json()["rows"]
    confirm = path+"?confirm_digest="+preview["digest"]
    assert client.post(confirm, files=files).status_code == 403
    assert client.post(confirm, files={"file": ("suppliers.csv", b"code,name\nS01,Changed\n")}, headers=local).status_code == 409
    for index in range(2):
        saved = client.post(confirm, files=files, headers=local).json()
        assert (saved["inserted_count"], saved["updated_count"], saved["ignored_count"]) == (1-index,index,2)
        rows = client.get("/suppliers", headers=local).json()["rows"]
        assert len(rows) == 1 and rows[0]["name"] == "First"
    assert len(client.get("/suppliers").json()["rows"]) == 3
    monkeypatch.setattr(workspaces, "TEST_DB", "unavailable")
    assert client.get("/settings", headers=local).status_code == 409
    assert not client.get("/settings").json()["import_workspace"]
