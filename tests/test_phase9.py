"""UI tests use a rollback-only connection to stockguard_ai_test."""
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
import streamlit as st
from streamlit.testing.v1 import AppTest

import src.database as db
from src.ui import state
from src.ui.dashboard import overview
from src.ui.language import PAGES, GROUPS
from src.inventory.projection import Policy
from src.utils.config import PROJECT_ROOT


@pytest.fixture
def workspace(mysql_engine, monkeypatch):
    st.cache_resource.clear()
    with mysql_engine.connect() as conn:
        tx = conn.begin()
        sf = sessionmaker(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
        with sf.begin() as s:
            demo = s.scalar(select(db.Store).where(db.Store.code == db.DEMO_STORE_CODE))
            blank = db.Store(code="UX-EMPTY-TEST", name="Blank shop", is_demo=False)
            s.add(blank)
            s.flush()
            ids = demo.id, blank.id
        monkeypatch.setattr(db,"create_mysql_engine",lambda:mysql_engine)
        monkeypatch.setattr(db,"create_session_factory",lambda engine:sf)
        try:
            yield sf, *ids
        finally:
            tx.rollback()
            st.cache_resource.clear()


def launch(n, sid, lang="fr"):
    path = PROJECT_ROOT/"app.py" if n is None else next((PROJECT_ROOT/"pages").glob(f"{n:02}_*.py"))
    app = AppTest.from_file(str(path),default_timeout=150)
    app.session_state["store_id"] = sid
    app.session_state["language"] = lang
    app.run()
    assert not app.exception and not app.error
    return app


@pytest.mark.mysql
@pytest.mark.parametrize("n",range(12))
def test_views(workspace,n):
    _,sid,_ = workspace
    a = launch(n,sid,"en")
    if n in (0,2,3,4,5):
        assert a.get("plotly_chart")
    if n in (1,2,3,4,5):
        assert a.get("download_button")
    if n == 1:
        assert a.get("file_uploader")
    if n == 4:
        assert "Final excess" in a.dataframe[0].value.columns
    if n in (6,7,8,9):
        assert not a.metric
        a.button[1 if n==7 else 0].click().run()
        assert not a.exception and not a.error and a.get("download_button")
    if n == 11:
        a.selectbox[0].select(14)
        a.button[0].click().run()
        assert a.session_state["pref_horizon"] == 14


@pytest.mark.mysql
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


@pytest.mark.mysql
def test_navigation_and_scope(workspace):
    _,sid,empty = workspace
    a = launch(None,sid)
    assert len(a.session_state["routes"]) == len(PAGES) == 12 and len(GROUPS) == 7
    assert a.session_state["snapshot"][1]["count"] == 35
    a.session_state["store_id"] = empty
    a.run()
    assert not a.exception and not a.get("plotly_chart")
    assert a.session_state["snapshot"][1]["count"] == 0
    assert len(a.get("download_button")) == 5
    a.button[-1].click().run()
    assert a.session_state["revision"] >= 3


@pytest.mark.mysql
def test_unknown_shop(workspace):
    a = AppTest.from_file(str(PROJECT_ROOT/"app.py"),default_timeout=60)
    a.session_state["store_id"] = -999
    a.run()
    assert a.error and not a.exception and not a.metric


@pytest.mark.mysql
def test_alert_resolution(workspace):
    sf,sid,empty = workspace
    with sf.begin() as s:
        p = s.scalar(select(db.Product).where(db.Product.store_id==sid))
        alert = db.Alert(store_id=sid,product_id=p.id,alert_type="stockout",severity="Critique",explanation="{}")
        s.add(alert)
        s.flush()
        aid = alert.id
    a = launch(10,sid)
    a.button[0].click().run()
    assert not a.exception
    with sf() as s:
        assert s.get(db.Alert,aid).is_resolved
    assert not launch(10,empty).dataframe


def test_invalidation(monkeypatch):
    class Session(dict):
        __setattr__ = dict.__setitem__
    context = Session(_shop=1)
    monkeypatch.setattr(state,"st",SimpleNamespace(session_state=context))
    assert state.memo("portfolio",30,lambda:10) == 10
    assert state.memo("portfolio",30,lambda:20) == 10
    context._shop = 2
    assert state.memo("portfolio",30,lambda:20) == 20
    state.invalidate()
    assert state.memo("portfolio",30,lambda:30) == 30


@pytest.mark.mysql
def test_language_switch(workspace):
    _,sid,_ = workspace
    a = launch(None,sid)
    assert a.session_state["routes"][0].title == "Tableau de bord"
    a.segmented_control[0].set_value("en").run()
    assert not a.exception and a.session_state["routes"][0].title == "Dashboard"
    assert a.session_state["snapshot"][1]["count"] == 35


@pytest.mark.mysql
def test_guided_upload(workspace):
    sf, demo, empty = workspace
    payload = b"sku,name,unit_price,purchase_cost\nLOCALUX,Local Tea,10,4\n"
    preview = launch(1, demo)
    preview.get("file_uploader")[0].upload("stock.csv", payload, "text/csv").run()
    assert not preview.exception and preview.info
    assert not any("Confirmer" in b.label for b in preview.button)
    a = launch(1, empty)
    a.get("file_uploader")[0].upload("stock.csv", payload, "text/csv").run()
    assert not a.exception and len(a.dataframe) >= 2
    rev = a.session_state["revision"]
    a.button[0].click().run()
    assert a.success and a.session_state["revision"] > rev
    with sf() as s:
        assert list(s.scalars(select(db.Product.store_id).where(db.Product.sku=="LOCALUX"))) == [empty]


@pytest.mark.mysql
def test_invalid_upload(workspace):
    _, _, empty = workspace
    a = launch(1, empty, "en")
    a.get("file_uploader")[0].upload("invalid.csv", b"sku\nA\n", "text/csv").run()
    assert not a.exception and a.error and not a.button
