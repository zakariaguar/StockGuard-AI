"""Validation F7 sur des exemples à flux vérifiables et une transaction dédiée."""
from dataclasses import FrozenInstanceError, replace
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

import src.database as db
from src.inventory.projection import DAY, Policy, project
from src.inventory.replenishment import recommend
from src.optimization.metrics import report
from src.optimization.objectives import Options
from src.optimization.preparation import Item
from src.optimization.solver import optimize
from src.simulation.comparison import differences
from src.simulation.engine import run
from src.simulation.scenario import Scenario
from src.simulation.sensitivity import sweep
from src.simulation.service import freeze, history, load, restore, save
from src.simulation.snapshot import ProductState, Snapshot, capture
from src.simulation.transform import transform

D = date(2026, 1, 1)


def fixture(receipts=(), store=1, pid=1, supplier=1, category="A"):
    days = tuple(project(D, 2, [2]*7, [po[:3] for po in receipts]))
    rec = recommend(D, 2, days, 0, 1, 1, None, None, 0, Policy())
    i = Item(store, pid, str(pid), D, days, 2, 100, 300, 2, rec["order_qty"],
             rec["order_date"], 1, supplier, 0, run="F2H-unit")
    return ProductState(i, category, 5, receipts)


def state(*products):
    return Snapshot(1, 7, products or (fixture(),))


@pytest.mark.parametrize("strategy", list("ABCD"))
def test_neutral_and_f6(strategy):
    source = state()
    options = Options(strategy)
    result = run(source, Scenario(), 1000, options)
    a = result["A"]["metrics"]
    assert a == result["B"]["metrics"] == result["C"]["metrics"]
    assert (a["sales"], a["lost"], a["margin"], a["spent"]) == (12, 2, 24, 10)
    items = [source.products[0].item]
    solution = optimize(items, 1000, options)
    after = report(items, 1000, options, solution, {})["after"]
    assert all(a[k] == after[k] for k in after)


@pytest.mark.parametrize("pct,expected", [(50, 21), (-50, 7), (-100, 0)])
def test_demand(pct, expected):
    result = run(state(), Scenario(demand=pct), 1000)
    assert result["B"]["metrics"]["demand"] == result["C"]["metrics"]["demand"] == expected
    if not expected:
        assert result["C"]["metrics"]["service"] is None
        assert result["C"]["metrics"]["priority"] is None
        assert result["C"]["metrics"]["qty"] == 0


def test_period_and_scope():
    source = state(fixture(), fixture(pid=2, supplier=2, category="B"))
    for kwargs in (dict(category="B"), dict(skus=("2",)), dict(supplier=2)):
        a, b = transform(source, Scenario(demand=50, first=2, last=3, **kwargs))
        assert a == source.products[0].item
        assert [x.demand for x in b.days] == [2, 3, 3, 2, 2, 2, 2]


def test_distinct_delay_effects_and_horizon():
    po = ("p", D+5*DAY, 4, 2)
    source = state(fixture((po, po)))
    i, = transform(source, Scenario(delay=2, future=False))
    assert i.days[-1].incoming == 4 and i.lead == 1
    i, = transform(source, Scenario(delay=3, supplier=2))
    assert not sum(d.incoming for d in i.days) and i.lead == 1
    i, = transform(source, Scenario(delay=3, existing=False))
    assert i.days[4].incoming == 4 and i.lead == 4
    r = run(state(), Scenario(delay=8), 1000)
    assert r["B"]["metrics"]["late"] == 1 and r["B"]["metrics"]["sales"] == 2
    assert r["C"]["metrics"]["unknown"] == 1 and r["C"]["metrics"]["recommended"] is None


@pytest.mark.parametrize("pct", [-100, -40, 20])
def test_budget(pct):
    r = run(state(), Scenario(budget=pct), 1000)
    c = r["C"]["metrics"]
    assert c["spent"] <= c["budget"] == 10*(100+pct)/100
    assert r["B"]["feasible"] == (pct >= 0)
    assert c["qty"] == int(c["budget"])


def test_future_cost_only_and_supplier():
    source = state(fixture((("p", D+2*DAY, 2, 1),)))
    r = run(source, Scenario(cost=50), 1000)
    # 4 ventes à coût historique 1 et 10 ventes nouvelles à coût 1,50.
    assert r["B"]["metrics"]["margin"] == 4*2 + 10*1.5
    assert r["B"]["metrics"]["spent"] == 15
    assert r["C"]["metrics"]["margin"] == 4*2 + 6*1.5
    assert r["B"]["metrics"]["revenue"] == r["A"]["metrics"]["revenue"]
    p = fixture()
    expensive = state(replace(p, item=replace(p.item, minimum_spend=800)))
    r = run(expensive, Scenario(cost=-50), 1000)
    assert not r["B"]["feasible"] and r["C"]["metrics"]["qty"] == 0


def test_combination_reproducibility():
    source = state()
    original = freeze(source)
    with pytest.raises(FrozenInstanceError):
        source.products[0].item.cost = 10
    scenario = Scenario(demand=30, delay=2, budget=-20, cost=15)
    a = run(source, scenario, 1000)
    a["C"]["rows"][0]["sales"] = -99
    b = run(source, scenario, 1000)
    assert a["C"]["metrics"] == b["C"]["metrics"]
    assert b["C"]["rows"][0]["sales"] >= 0
    assert b["C"]["metrics"]["demand"] == 18.2
    assert b["B"]["rows"][0]["lead"] == 3
    assert b["B"]["rows"][0]["purchase"] == 1.15
    assert freeze(source) == original and restore(original) == source


@pytest.mark.parametrize("kwargs", [
    dict(demand=-101), dict(demand=float("nan")), dict(delay=-1), dict(budget=-101), dict(cost=-100),
    dict(delay=1, future=False, existing=False), dict(first=5, last=2), dict(last=8),
    dict(skus=("X",)), dict(category="Z"), dict(supplier=9), dict(skus=("1",), supplier=1)])
def test_invalid(kwargs):
    with pytest.raises(ValueError):
        transform(state(), Scenario(**kwargs))


def test_impact():
    delta = differences(dict(service=80, qty=0), dict(service=90, qty=10))
    assert delta["service"] == dict(points=10, delta=10, relative=12.5)
    assert delta["qty"]["relative"] is None


@pytest.mark.parametrize("field", ["demand", "budget", "delay", "cost"])
def test_sensitivity(field):
    source = state()
    rows = sweep(source, field, 1000, levels=[0, 2], scope=Scenario(demand=50, budget=-10))
    assert rows[0]["sales"] == 12
    assert rows[1]["lost"] == run(source, Scenario(**{field: 2}), 1000)["C"]["metrics"]["lost"]


def test_solver_error(monkeypatch):
    monkeypatch.setattr("src.simulation.engine.optimize", lambda *a: SimpleNamespace(
        plan=None, status="Sans solution validée", note="TimeLimit"))
    with pytest.raises(ValueError, match="TimeLimit"):
        run(state(), Scenario())


def check_archive(original, restored):
    if isinstance(original, dict):
        assert original.keys() == restored.keys()
        for key in original:
            check_archive(original[key], restored[key])
    elif isinstance(original, list):
        for x, y in zip(original, restored, strict=True):
            check_archive(x, y)
    elif isinstance(original, float):
        assert restored == pytest.approx(original, abs=1e-10, rel=1e-14)
    else:
        assert original == restored


@pytest.mark.mysql
def test_mysql_isolation_and_receipts(mysql_engine):
    db.initialize_database(mysql_engine)
    with db.create_session_factory(mysql_engine)() as s:
        a, b = [db.Store(code=uuid4().hex, name="F7", is_demo=True) for _ in range(2)]
        s.add_all([a, b])
        s.flush()
        p = db.StoreScopedRepository(s, a.id).create_product(
            "sku", "F7", Decimal(3), Decimal(1), initial_stock=2, lead_time_days=1, is_demo_generated=True)
        s.add(db.Sale(store_id=a.id, product_id=p.id, sale_date=D, quantity_sold=2))
        for t in range(1, 8):
            s.add(db.Forecast(store_id=a.id, product_id=p.id, run_id="F2H-check", target_date=D+t*DAY,
                              horizon_days=7, predicted_qty=2, model_name="moving_average"))
        for status in ("cancelled", "received", "in_transit"):
            s.add(db.PurchaseOrder(store_id=a.id, product_id=p.id, status=status, order_reference=status,
                                   order_date=D, expected_delivery_date=D+DAY, quantity_ordered=2,
                                   unit_cost=Decimal(1), total_cost=Decimal(2)))
        s.flush()
        def operational():
            return {
                t.name: s.execute(select(t).where(t.c.store_id == a.id).order_by(t.c.id)).all()
                for t in db.Base.metadata.tables.values() if t.name != "simulations" and "store_id" in t.c}
        before = operational()
        snap = capture(s, a.id, 7)
        assert len(snap.products[0].receipts) == 1
        result = run(snap, Scenario(delay=3), 1000)
        assert result["B"]["metrics"]["incoming"] == 2
        key = save(s, a.id, "F7", snap, result)
        restored, saved = load(s, a.id, key)
        assert restored == snap
        check_archive(result, saved)
        assert not history(s, b.id)
        with pytest.raises(ValueError):
            load(s, b.id, key)
        with pytest.raises(ValueError):
            save(s, b.id, "étranger", snap, result)
        assert operational() == before


def test_streamlit(monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from src.utils.config import PROJECT_ROOT
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    db.initialize_database(engine)
    st.cache_resource.clear()
    monkeypatch.setattr(db, "create_mysql_engine", lambda: engine)
    monkeypatch.setattr("src.simulation.snapshot.capture", lambda *args: state())
    try:
        app = AppTest.from_file(str(PROJECT_ROOT / "pages/07_Simulation_des_scenarios.py"), default_timeout=60).run()
        app.selectbox[1].select(7).run()
        app.button[1].click().run()
        assert not app.exception and len(app.metric) == 9 and len(app.get("plotly_chart")) == 2
        assert app.get("download_button")
        app.button[0].click().run()
        assert not app.metric
    finally:
        st.cache_resource.clear()
        engine.dispose()
