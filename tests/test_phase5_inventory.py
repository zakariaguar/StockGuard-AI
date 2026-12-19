"""F3–F5 : calculs indépendants du SGBD et intégration isolée."""
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from src.database import (Alert, Forecast, Sale, Store, StoreScopedRepository, create_session_factory,
                          initialize_database)
from src.inventory.overstock import overstock
from src.inventory.projection import DAY, Policy, project
from src.inventory.replenishment import recommend
from src.inventory.service import analyze, record
from src.inventory.stockout import stockout

D = date(2026, 1, 1)
P = Policy()


@pytest.mark.parametrize("qty,delay,lost,level", [
    (0, 0, 10, "Critique"), (2, 1, 8, "Critique"), (6, 3, 4, "Élevé"),
    (10, 5, 0, "Élevé"), (20, None, 0, "Normal"),
])
def test_stockout(qty, delay, lost, level):
    days = project(D, qty, [2]*5)
    result = stockout(D, qty, days, 1, 3, P)
    assert (result["delay"], result["lost"], result["risk"]) == (delay, lost, level)
    assert all(d.remaining >= 0 for d in days)


def test_safety_and_configurable_risk():
    days = project(D, 10, [2]*5)
    result = stockout(D, 10, days, 4, 1, Policy(1, 2))
    assert result["low"] == D + 4*DAY and result["risk"] == "Faible"
    with pytest.raises(ValueError):
        Policy(8, 1)


def test_receipts_timing_and_duplicates():
    po = ("a", D + 2*DAY, 8)
    early = project(D, 3, [3, 3, 3], [po, po, ("old", D, 20)])
    late = project(D, 3, [3, 3, 3], [("b", D + 3*DAY, 8)])
    assert sum(x.incoming for x in early) == 8 and early[-1].remaining == 2
    assert late[1].lost == 3 and late[-1].remaining == 5
    with pytest.raises(ValueError):
        project(D, 0, [1], [po, ("a", D+DAY, 7)])


def test_overstock_and_reservations():
    args = (100, 10, Decimal("2.5"), project(D, 90, [2]*7), 5, 30)
    r = overstock(*args, P)
    assert r["coverage"] == 45 and r["excess"] == 25
    assert r["capital"] == Decimal("62.5") and r["total_value"] == 250
    assert overstock(*args, Policy(cover_days=60))["excess"] == 0


def test_zero_demand():
    r = overstock(10, 0, 2, project(D, 10, [0]*7), 2, 10, P)
    assert r["coverage"] is None and r["zero_demand"] and r["excess"] == 8


@pytest.mark.parametrize("demand", [None, [], [None], [-1], [float("nan")]])
def test_no_fabricated_demand(demand):
    with pytest.raises(ValueError):
        project(D, 10, demand)


def plan(stock=5, lead=2, orders=(), minimum=1, maximum=None, cap=None):
    days = project(D, stock, [2]*10, orders)
    return recommend(D, stock, days, 2, lead, minimum, maximum, cap, 0, P)


def test_reorder_and_timing():
    r = plan()
    assert (r["rop"], r["position"], r["order_qty"], r["order_date"]) == (6, 5, 15, D)
    assert plan(stock=10)["order_date"] == D + 2*DAY
    assert plan(stock=100)["order_qty"] == 0
    assert plan(stock=0)["order_qty"] == 16
    assert plan(lead=0)["rop"] == 2


def test_delivery_not_double_counted():
    assert plan(orders=[("a", D+DAY, 30)])["order_qty"] == 0
    assert plan(orders=[("a", D+5*DAY, 30)])["order_qty"] == 5
    assert plan(orders=[("a", D+3*DAY, 2)])["order_qty"] == 13


def test_constraints():
    assert plan(minimum=20)["order_qty"] == 20
    assert plan(maximum=4)["order_qty"] == 4
    assert plan(cap=6)["order_qty"] == 5
    assert plan(minimum=6, cap=6)["order_qty"] == 0
    assert plan(lead=11)["order_qty"] is None
    assert plan(lead=10)["order_qty"] is None


@pytest.mark.mysql
def test_alert_persistence_and_isolation(mysql_engine):
    initialize_database(mysql_engine)
    sf = create_session_factory(mysql_engine)
    # Données de ce test seulement, transaction annulée à la fermeture.
    with sf() as s:
        a, b = [Store(code=uuid4().hex, name="Phase5", is_demo=True) for _ in range(2)]
        s.add_all([a, b])
        s.flush()
        for store in (a, b):
            product = StoreScopedRepository(s, store.id).create_product(
                "A", "A", Decimal(4), Decimal(1), initial_stock=1, lead_time_days=2, is_demo_generated=True)
            s.add(Sale(store_id=store.id, product_id=product.id, sale_date=D, quantity_sold=1))
            for i in range(1, 8):
                s.add(Forecast(store_id=store.id, product_id=product.id, target_date=D+i*DAY,
                               run_id="F2H-test" if store is a else "FC-old", horizon_days=7,
                               predicted_qty=3, model_name="moving_average", wape=Decimal("0.8")))
        s.flush()
        rows, paths = analyze(s, a.id, 7)
        assert len(paths) == 1 and rows[0]["lost"] == 20 and rows[0]["reliability"] == "Fragile"
        other, paths = analyze(s, b.id, 7)
        assert not paths and "lost" not in other[0]
        with pytest.raises(ValueError):
            record(s, b.id, rows)
        assert record(s, a.id, rows) == 2 and record(s, a.id, rows) == 0
        assert not s.scalars(select(Alert).where(Alert.store_id == b.id)).all()
        s.expire_all()
        alerts = s.scalars(select(Alert).where(Alert.store_id == a.id)).all()
        assert {r.alert_type for r in alerts} == {"stockout", "replenishment"}
        assert all(r.shortage_qty == 20 for r in alerts)
