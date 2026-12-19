"""Parcours Streamlit réel sur ORM éphémère. Aucun accès à MySQL."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool
import streamlit as st
from streamlit.testing.v1 import AppTest

import src.database as db
from src.utils.config import PROJECT_ROOT


def test_streamlit_forecasts(monkeypatch, tmp_path):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    store = db.initialize_database(engine)
    sf = db.create_session_factory(engine)
    with db.session_scope(sf) as session:
        repo = db.StoreScopedRepository(session, store.id)
        for sku, n in (("A", 110), ("B", 5), ("C", 0)):
            product = repo.create_product(sku, sku, Decimal("10"), Decimal("4"))
            session.add_all([db.Sale(store_id=store.id, product_id=product.id,
                                     sale_date=date(2025, 1, 1) + timedelta(days=110-n+i),
                                     quantity_sold=10) for i in range(n)])
    st.cache_resource.clear()
    monkeypatch.setattr(db, "create_mysql_engine", lambda: engine)
    monkeypatch.setattr(db, "check_connection", lambda engine: (True, ""))
    monkeypatch.setattr("src.utils.config.get_app_paths", lambda: type("Paths", (), {"models": tmp_path}))
    try:
        app = AppTest.from_file(str(next((PROJECT_ROOT / "pages").glob("02*.py"))), default_timeout=90).run()
        assert not app.exception and not app.error
        app.slider[0].set_value(14)
        app.selectbox[1].select(7)
        app.button[0].click().run()
        assert not app.exception and len(app.metric) == 4 and app.get("plotly_chart")
        assert len(app.selectbox) == 3
        app.button[1].click().run()
        assert not app.exception and app.warning
        app.selectbox[0].select("B — B").run()
        assert not app.exception and len(app.metric) == 4
        with db.session_scope(sf) as session:
            rows = session.scalars(select(db.Forecast)).all()
            assert len(rows) == 153 and len({r.run_id for r in rows}) == 2
            assert sum(r.mae is None for r in rows) == 51
    finally:
        st.cache_resource.clear()
        engine.dispose()
