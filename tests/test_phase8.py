from dataclasses import replace
from datetime import date
from uuid import uuid4

import pandas as pd
import pytest
from sqlalchemy import select, func
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

import src.database as db
from src.evaluation.backtesting import history_state, observations, windows
from src.evaluation.comparison import compare, prepare_policies
from src.explainability.counterfactual import experiment, ACTIONS
from src.explainability.optimization import explain_plan
from src.explainability.service import explain
from src.forecasting.service import load_store_sales_dataframe, run_forecast_for_store
from src.inventory.projection import DAY, project
from src.optimization.objectives import Options
from src.optimization.solver import optimize
from src.preprocessing import validate_and_clean_dataframe, commit_import_to_mysql
from src.simulation.engine import run
from src.simulation.scenario import Scenario
from src.simulation.snapshot import capture

ORIGIN = date(2025, 1, 20)


def series():
    return pd.DataFrame([dict(sku="X", product_id=7, sale_date=ORIGIN+k*DAY,
                              quantity_sold=2) for k in range(-10, 8)])


def case():
    return history_state(series(), 3, ORIGIN, 7, ())


@pytest.mark.parametrize("amount", [0, 99, 200, 500, 10000])
@pytest.mark.parametrize("strategy", list("ABCD"))
def test_common(amount, strategy):
    state, past = case()
    inputs = prepare_policies(state, past, ())
    assert inputs["H"] is inputs["P3"]
    reports = compare(state, inputs, amount, Options(strategy))
    for r in reports.values():
        m = r["metrics"]
        assert r["feasible"] and m["spent"]*100 <= amount
        assert m["initial"] == 12 and m["demand"] == 14
        assert m["sales"]+m["lost"] == 14
        assert m["final"] == 12+m["qty"]-m["sales"]
        assert m["margin"] == m["sales"]*60/100
        assert m["service"] == m["priority"]


def test_cutoff():
    df = series()
    df.loc[df.sale_date > ORIGIN, "quantity_sold"] = 900
    state, _ = case()
    assert state == history_state(df, 3, ORIGIN, 7, ())[0]
    assert observations(df, state, ()) == {7: [900]*7}
    assert windows(df, 7, ORIGIN+7*DAY, 2, ()) == [ORIGIN-7*DAY, ORIGIN]
    with pytest.raises(ValueError, match="inconnue"):
        observations(df.iloc[:-1], state, ())


def test_replay():
    state, past = case()
    inputs = prepare_policies(state, past, ())
    for r in compare(state, inputs, 0).values():
        m = r["metrics"]
        assert m["lost"] == 2 and m["short_days"] == m["outage_days"] == 1
        assert m["shortage"] == 1 and m["revenue"]*100 == 12*160
    for r in compare(state, inputs, 1000, actual={7: [0]*7}).values():
        assert r["metrics"]["service"] is r["metrics"]["priority"] is None
    with pytest.raises(ValueError):
        compare(state, inputs, 0, actual={7: [None]*7})


def test_receipt_once():
    state, past = case()
    r = state.products[0]
    po = ("one", ORIGIN+3*DAY, 2, 1)
    i = replace(r.item, days=tuple(project(ORIGIN, 12, [2]*7, [po[:3]])))
    state = replace(state, products=(replace(r, item=i, receipts=(po, po)),))
    for report in compare(state, prepare_policies(state, past, ()), 0).values():
        assert report["metrics"]["incoming"] == 2 and report["metrics"]["final"] == 0


@pytest.mark.parametrize("action", ACTIONS)
def test_counterfactual(action):
    state, _ = case()
    result = experiment(state, 7, action, 100, Options())
    assert result["before"]["selected"] == 1
    assert result["after"]["status"] == "Optimal"
    if action == ACTIONS[0]:
        assert result["after"]["metrics"]["budget"] == 1.1
    if action == ACTIONS[1]:
        assert result["after"]["priority"] == 4
    if action == ACTIONS[2]:
        assert result["after"]["lead"] == 2
    assert state == case()[0]


def test_minimum_and_rejections():
    state, _ = case()
    i = state.products[0].item
    for minimum in [0, 50000]:
        item = replace(i, minimum_spend=minimum)
        sol = optimize([item], 100)
        info = explain_plan(item, sol, Options(), 100, [item])
        assert info["rejected"] == item.need-sol.plan[7]
        assert "budget" not in info["simple"]
        if minimum:
            assert "Minimum" in info["simple"]
            assert optimize([item], 100, force=7).status == "Irréalisable"
        else:
            assert "Partiellement" in info["simple"]
            assert optimize([item], 50, force=7).status == "Irréalisable"


def test_foreign_store():
    state, past = case()
    with pytest.raises(ValueError):
        prepare_policies(replace(state, store=5), past, ())


@pytest.mark.mysql
def test_private_journey(mysql_engine, tmp_path, monkeypatch):
    # Une transaction externe englobe aussi les commits des services F1/F2.
    with mysql_engine.connect() as conn:
        tx = conn.begin()
        sf = sessionmaker(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
        with sf.begin() as s:
            store = db.Store(code="F8-"+uuid4().hex[:10], name="Atelier privé", is_demo=False)
            s.add(store)
            s.flush()
            sid = store.id
            end = s.scalar(select(func.current_date()))

        def ingest(kind, rows):
            data = validate_and_clean_dataframe(pd.DataFrame(rows), kind)
            commit_import_to_mysql(sf, sid, data, kind+".csv", "csv")

        ingest("suppliers", [dict(code="LOCAL", name="Local", lead_time_days=2, min_order_amount=5)])
        skus = ["ATELIER", "NEUF", "VIDE"]
        ingest("products", [dict(sku=k, name=k, unit_price=9, purchase_cost=4, safety_stock=3,
                                 supplier_code="LOCAL", lead_time_days=2) for k in skus])
        ingest("inventory", [dict(sku=k, quantity_on_hand=5 if k=="ATELIER" else 500) for k in skus])
        ingest("sales", [dict(sku="ATELIER", sale_date=str(end-j*DAY), quantity_sold=4, revenue=36)
                         for j in range(100)] + [dict(sku="NEUF", sale_date=str(end), quantity_sold=1, revenue=9)])
        rid, results, n = run_forecast_for_store(sf, sid, models_dir=tmp_path)
        assert n == 102 and {r.sku for r in results} == set(skus)
        with sf() as s:
            assert set(s.scalars(select(db.Forecast.store_id).where(db.Forecast.run_id == rid))) == {sid}
            state = capture(s, sid, 30)
            assert len(state.products) == 2 and "VIDE" in dict(state.excluded)
            i = state.products[0].item
            assert (i.cost, i.minimum_spend, i.lead, i.available) == (400, 500, 2, 5)
            assert run(state, Scenario(demand=30))["C"]["feasible"]
            info = explain(s, sid, "ATELIER")
            assert info["Prévision"]["model"] == "moving_average"
            assert len(info["Prévision"]["validation"]) == 3
            assert info["Stocks"]["lost"] == 115 and info["Stocks"]["empty"] == end+2*DAY
            assert info["Commande"]["point"] == 11 and info["Commande"]["quantity"] == 31
            assert info["Optimisation"]["selected"] == 31 and info["Optimisation"]["margin"] == 155
            assert info["Stocks"]["daily"][1]["cumul_servi"] == 5
            new = explain(s, sid, "NEUF")
            assert new["Stocks"]["excess"] > 0 and new["Prévision"]["test"] is None
            assert "error" in explain(s, sid, "VIDE")
            df, _ = load_store_sales_dataframe(s, sid)
            reports = compare(state, prepare_policies(state, df, ()), 5000)
            assert all(r["feasible"] and len(r["rows"]) == 2 for r in reports.values())
        monkeypatch.setattr(db, "create_mysql_engine", lambda: mysql_engine)
        monkeypatch.setattr(db, "create_session_factory", lambda engine: sf)
        for page, downloads in (("08_Explicabilite", 1), ("09_Comparaison_des_strategies", 3)):
            app = AppTest.from_file("../pages/"+page+".py", default_timeout=120)
            app.session_state["store_id"] = sid
            app.run()
            assert not app.exception
            app.button[0].click().run()
            assert not app.exception and not app.error and len(app.get("download_button")) == downloads
            if downloads == 3:
                assert len(app.get("plotly_chart")) == 2 and len(app.metric) == 4
                app.radio[0].set_value("Backtesting").run()
                app.button[0].click().run()
                assert not app.exception and len(app.metric) == 4
            else:
                app.radio[0].set_value("Technique").run()
                assert not app.exception and app.dataframe
        tx.rollback()
        assert conn.scalar(select(db.Store.id).where(db.Store.id == sid)) is None


def test_reproducible_and_masked():
    state, past = case()
    inputs = prepare_policies(state, past, ())
    a = compare(state, inputs, 100)
    b = compare(state, inputs, 100)
    c = compare(state, inputs, 100, shock=30)
    for p in a:
        assert a[p]["rows"] == b[p]["rows"]
        assert a[p]["metrics"]["qty"] == c[p]["metrics"]["qty"]
        assert a[p]["metrics"]["demand"]*13 == c[p]["metrics"]["demand"]*10
    with pytest.raises(ValueError):
        compare(state, inputs, 100, actual={7: [1]*7}, shock=30)


def test_pack_and_capacity():
    state, _ = case()
    i = replace(state.products[0].item, pack=2, minimum=2, need=10, capacity=12, order=ORIGIN)
    sol = optimize([i], 1000)
    info = explain_plan(i, sol, Options(), 1000, [i])
    assert info["capacity_limited"] and info["eligible"] == 6
    assert info["selected"] % 2 == 0 and info["rejected"] == 8
    assert i.replay(2)[2].incoming == 0 and i.replay(2)[3].incoming == 2
