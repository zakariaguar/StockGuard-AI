"""Persistance explicite de plans contrôlés, sans création de commandes."""
from dataclasses import asdict
from decimal import Decimal
import json
from uuid import uuid4

from sqlalchemy import func, select

from src.database import OptimizationResult as Result
from .metrics import report
from .preparation import prepare


def save_plan(session, store, items, excluded, budget, options, solution, timeout):
    current, gaps = prepare(session, store, len(items[0].days))
    if items != current or excluded != gaps:
        raise ValueError("Les données ont changé ou le magasin diffère. Relancer le calcul.")
    data = report(items, budget, options, solution, excluded)
    run = "F6-" + uuid4().hex
    rows = data.pop("rows")
    data.update(options=asdict(options), timeout=timeout, solver="HiGHS", version=1)
    for row in rows:
        session.add(Result(store_id=store, product_id=row["pid"], run_id=run,
                           strategy=options.strategy, solver_name="HiGHS", solver_status=solution.status,
                           budget_limit=Decimal(budget)/100, recommended_qty=row["qty"],
                           allocated_cost=Decimal(str(row["cost"])), expected_margin=Decimal(str(row["margin"])),
                           unmet_demand_qty=Decimal(str(row["lost"])),
                           explanation=json.dumps(dict(summary=data, row=row), ensure_ascii=False, allow_nan=False)))
    session.flush()
    return run


def history(session, store):
    return session.execute(select(Result.run_id, Result.strategy, func.max(Result.created_at))
                           .where(Result.store_id == store, Result.run_id.like("F6-%"))
                           .group_by(Result.run_id, Result.strategy)
                           .order_by(func.max(Result.created_at).desc(), func.max(Result.id).desc())).all()


def load_plan(session, store, run):
    records = session.scalars(select(Result.explanation).where(
        Result.store_id == store, Result.run_id == run, Result.run_id.like("F6-%")).order_by(Result.id))
    entries = [json.loads(x) for x in records]
    if not entries:
        raise ValueError("Plan introuvable dans ce magasin.")
    return entries[0]["summary"] | {"rows": [x["row"] for x in entries]}
