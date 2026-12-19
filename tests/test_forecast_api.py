"""Parcours REST réel sur ORM éphémère. Aucun accès à MySQL."""
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

import src.database as db
from src.utils.config import PROJECT_ROOT


def test_api_forecasts(monkeypatch, tmp_path, api_client):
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

    monkeypatch.setattr("src.utils.config.get_app_paths", lambda: type("Paths", (), {"models": tmp_path}))
    try:
        c = api_client(sf, store.code)
        params = {"validation_days":14,"confirm":True}
        first = c.post("/forecasts", json=dict(params,skus=["A"])).json()
        assert first["count"] == 51
        assert len(first["results"][0]["horizon_forecasts"]["7"]) == 7
        second = c.post("/forecasts",json=params).json()
        assert second["count"] == 102
        assert len(c.get("/forecasts?sku=B&horizon=7").json()["rows"]) == 7
        with db.session_scope(sf) as session:
            rows = session.scalars(select(db.Forecast)).all()
            assert len(rows) == 153 and len({r.run_id for r in rows}) == 2
            assert sum(r.mae is None for r in rows) == 51
    finally:
        engine.dispose()
