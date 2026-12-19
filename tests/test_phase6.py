"""Contrôles directs, exhaustifs et intégration F6."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
from itertools import product
from types import SimpleNamespace
from uuid import uuid4

import pulp
import pytest
from sqlalchemy import select

from src.database import (Forecast, OptimizationResult, Sale, Store, StoreScopedRepository,
                          create_session_factory, initialize_database)
from src.inventory.projection import DAY, project
from src.optimization.model import build, eligibility
from src.optimization.objectives import Options, coefficients
from src.optimization.preparation import Item, cents, prepare
from src.optimization.service import history, load_plan, save_plan
from src.optimization.solver import optimize
from src.optimization.validation import integer, validate

D = date(2026, 1, 1)


def item(pid=1, stock=0, demand=(2, 2, 2), receipts=(), **kw):
    return replace(Item(1, pid, str(pid), D, tuple(project(D, stock, demand, receipts)),
                        stock, 100, 200, 1, 6, D, 0, 1, 0), **kw)


def solve(items, budget, strategy="B"):
    result = optimize(items, budget, Options(strategy))
    assert result.status in ("Optimal", "Aucun éligible", "Budget nul"), result.note
    validate(items, result.plan, budget)
    return result.plan


@pytest.mark.parametrize("budget,qty", [(0, 0), (99, 0), (100, 1), (299, 2), (600, 6), (800, 6)])
def test_strict_budget(budget, qty):
    plan = solve([item()], budget)
    assert type(plan[1]) is int and plan[1] == qty


def test_priority_margin_and_volume_disagree():
    items = [item(cost=200, price=900), item(2, cost=50, price=70), item(3, priority=5)]
    for k, pid, qty in [("A", 1, 1), ("B", 2, 4), ("C", 3, 2)]:
        plan = solve(items, 200, k)
        assert plan[pid] == qty and sum(plan.values()) == qty


@pytest.mark.parametrize("strategy", list("ABCD"))
def test_exhaustive(strategy):
    # Les trois séries ont des plafonds de ventes vérifiables à la main.
    items = [item(demand=(1, 1.5), need=4, cost=90, price=250),
             item(2, demand=(1, 3), need=4, cost=50, price=80, priority=2),
             item(3, demand=(9, 2), lead=1, need=3, cost=80, price=95, priority=5)]
    def score(q):
        a, b, c = min(q[0], 2.5), q[1], min(q[2], 2)
        margin, service, weighted = 160*a+30*b+15*c, a+b+c, a+2*b+5*c
        value = dict(A=margin, B=service, C=weighted,
                     D=40*margin/550 + 35*service/8.5 + 25*weighted/20.5)
        return value[strategy], -(90*q[0]+50*q[1]+80*q[2])

    best = max(score(q) for q in product(range(5), range(5), range(4)) if -score(q)[1] <= 315)
    plan = solve(items, 315, strategy)
    assert score([plan[i.pid] for i in items]) == pytest.approx(best)


def test_no_retroactive_sales_or_receipt_duplication():
    po = ("PO", D+2*DAY, 3)
    i = item(demand=(8, 2, 2), lead=1, receipts=(po, po))
    assert solve([i], 1000)[1] == 1
    assert sum(d.lost for d in i.replay(1)) == 8
    assert solve([item(stock=10)], 1000, "A")[1] == 0


def test_negative_or_zero_margin():
    assert solve([item(price=80)], 900, "A")[1] == 0
    assert solve([item(price=100)], 900, "A")[1] == 0
    assert coefficients([item(price=100)], {1: 6}, Options())[0] == 0
    assert solve([item(stock=20)], 900, "D")[1] == 0


def test_lots_bounds_and_capacity_at_later_receipt():
    i = item(minimum=3, maximum=5, pack=2)
    assert solve([i], 300)[1] == 0
    assert solve([i], 900)[1] == 4
    i = item(capacity=7, reserved=1, receipts=(("PO", D+2*DAY, 5),), demand=(1, 5, 8))
    assert solve([i], 900)[1] == 2
    with pytest.raises(ValueError):
        validate([i], {1: 3}, 900)


def test_supplier_minimum_same_date_only():
    i = item(need=2, minimum_spend=300)
    j = replace(i, pid=2)
    assert solve([i, j], 299) == {1: 0, 2: 0}
    assert sum(solve([i, j], 300).values()) == 3
    assert solve([i, replace(j, order=D+DAY)], 500) == {1: 0, 2: 0}
    with pytest.raises(ValueError):
        validate([i], {1: 2}, 500)


def test_safety_soft():
    i = item(demand=(0, 0), safety=3)
    assert optimize([i], 100, Options("C", reserve=50)).plan == {1: 1}
    assert solve([i], 100, "C") == {1: 0}


@pytest.mark.parametrize("bad", [None, "NaN", -1, 0.123])
def test_invalid_money(bad):
    with pytest.raises(ValueError):
        cents(bad)


def test_input_validation():
    for bad in [item(cost=0), item(priority=0), item(order=None), item(lead=4), item(days=())]:
        with pytest.raises(ValueError):
            optimize([bad], 100)
    with pytest.raises(ValueError):
        Options(weights=(70, 20, 0))
    with pytest.raises(ValueError):
        optimize([item(), item(2, store=2)], 500)
    with pytest.raises(ValueError):
        integer(4.1)
    with pytest.raises(ValueError):
        validate([item()], {1: 1}, 99)
    assert integer(3.99999999) == 4
    assert optimize([], 100).status == "Aucun éligible"


def test_infeasible_and_timeout(monkeypatch):
    import src.optimization.solver as solver

    def impossible(*args):
        model, q, *rest = build(*args)
        model += q[1] >= 2
        return model, q, *rest

    monkeypatch.setattr(solver, "build", impossible)
    result = optimize([item()], 100)
    assert result.plan is None and result.status == "Irréalisable"
    monkeypatch.setattr(solver, "build", build)
    monkeypatch.setattr(pulp.LpProblem, "solve", lambda *a: SimpleNamespace(
        status=pulp.LpSolveStatus.TimeLimit, has_solution=False))
    assert optimize([item()], 100).plan is None

    def fail(*args):
        raise RuntimeError()

    monkeypatch.setattr(pulp.LpProblem, "solve", fail)
    assert optimize([item()], 100).status == "Erreur solveur"


def test_feasible_is_not_optimal(monkeypatch):
    original = pulp.LpProblem.solve

    def stopped(*args):
        original(*args)
        return SimpleNamespace(status=pulp.LpSolveStatus.TimeLimit, has_solution=True)

    monkeypatch.setattr(pulp.LpProblem, "solve", stopped)
    result = optimize([item()], 200)
    assert result.status == "Réalisable" and result.plan == {1: 2}


@pytest.mark.mysql
def test_mysql_plan(mysql_engine):
    initialize_database(mysql_engine)
    with create_session_factory(mysql_engine)() as s:
        a, b = [Store(code=uuid4().hex, name="F6", is_demo=True) for _ in range(2)]
        s.add_all([a, b])
        s.flush()
        p = StoreScopedRepository(s, a.id).create_product(
            "sku", "F6", Decimal(3), Decimal(1), initial_stock=1, lead_time_days=1, is_demo_generated=True)
        s.add(Sale(product_id=p.id, store_id=a.id, sale_date=D, quantity_sold=2))
        for t in range(1, 8):
            s.add(Forecast(store_id=a.id, product_id=p.id, run_id="F2H-check", target_date=D+t*DAY,
                           horizon_days=7, predicted_qty=2, model_name="moving_average"))
        s.flush()
        items, gaps = prepare(s, a.id, 7)
        options = Options()
        sol = optimize(items, 500, options)
        run = save_plan(s, a.id, items, gaps, 500, options, sol, 10)
        s.expire_all()
        assert load_plan(s, a.id, run)["units"] == 5
        assert not history(s, b.id)
        with pytest.raises(ValueError):
            load_plan(s, b.id, run)
        assert s.scalar(select(OptimizationResult).where(OptimizationResult.run_id == run)).allocated_cost == 5
        with pytest.raises(ValueError):
            save_plan(s, b.id, items, gaps, 500, options, sol, 10)


def test_streamlit(monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from sqlalchemy import create_engine
    from sqlalchemy.pool import StaticPool
    import src.database as db
    from src.utils.config import PROJECT_ROOT

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    store = initialize_database(engine)
    st.cache_resource.clear()
    monkeypatch.setattr(db, "create_mysql_engine", lambda: engine)
    monkeypatch.setattr("src.optimization.preparation.prepare", lambda s, sid, h: ([item(store=store.id)], {}))
    try:
        app = AppTest.from_file(str(PROJECT_ROOT / "pages/06_Optimisation_budgetaire.py"), default_timeout=60).run()
        app.button[0].click().run()
        assert not app.exception and len(app.metric) == 8 and len(app.get("plotly_chart")) == 3
        assert app.get("download_button")
    finally:
        st.cache_resource.clear()
        engine.dispose()


def test_zero_weight_component_and_custom_priorities():
    items = [item(price=100), item(2, priority=5, price=100)]
    options = Options("D", (100, 0, 0))
    assert optimize(items, 600, options).plan == {1: 0, 2: 0}
    options = Options("C", priorities=(10, 2, 3, 4, 5))
    assert optimize(items, 600, options).plan == {1: 6, 2: 0}


def test_bad_calendar_and_capacity():
    i = item()
    with pytest.raises(ValueError):
        optimize([replace(i, days=i.days[1:])], 100)
    with pytest.raises(ValueError):
        optimize([item(stock=8, capacity=2)], 100)
