"""A : référence optimisée. B : décisions figées. C : adaptation F5/F6."""
from dataclasses import asdict
from datetime import date
from decimal import Decimal
import json
from time import perf_counter

from src.optimization.objectives import Options
from src.optimization.solver import optimize
from .comparison import assess, differences
from .recommendations import advise
from .transform import adjust, transform


def serializable(value):
    def convert(x):
        if isinstance(x, Decimal):
            return float(x)
        if isinstance(x, date):
            return x.isoformat()
        raise TypeError(type(x).__name__)
    return json.loads(json.dumps(value, default=convert, allow_nan=False))


def solve_case(state, items, budget, options, timeout):
    solution = optimize(items, budget, options, timeout)
    if solution.plan is None:
        raise ValueError(f"{solution.status} : {solution.note}")
    result = assess(state, items, solution.plan, {i.pid: i.order for i in items}, budget, options, solution)
    if not result["feasible"]:
        raise ValueError("Plan F6 rejeté au contrôle de faisabilité.")
    return result, solution.plan


def run(state, scenario, budget=350000, options=Options(), timeout=30):
    start = perf_counter()
    scenario.check(state)
    if not state.products or type(budget) is not int or not 0 <= budget < 10**14:
        raise ValueError("Instantané vide ou budget invalide.")
    changed_budget = adjust(budget, scenario.budget)
    if changed_budget >= 10**14:
        raise ValueError("Budget simulé hors limites.")
    initial = tuple(r.item for r in state.products)
    a, plan = solve_case(state, initial, budget, options, timeout)
    tick = perf_counter()
    changed = transform(state, scenario)
    transform_time = perf_counter()-tick
    b = assess(state, changed, plan, {i.pid: i.order for i in initial}, changed_budget, options)
    c, _ = solve_case(state, changed, changed_budget, options, timeout)
    gaps = {name: differences(x["metrics"], y["metrics"]) for name, x, y in
            (("B-A", a, b), ("C-B", b, c), ("C-A", a, c))}
    output = serializable(dict(store=state.store, origin=initial[0].origin, horizon=state.horizon,
        kind=scenario.kind, scenario=asdict(scenario), options=asdict(options), timeout=timeout,
        budget_cents=budget, excluded=dict(state.excluded), A=a, B=b, C=c, gaps=gaps,
        advice=advise(a, b, c), transform_seconds=transform_time, version=1))
    output["seconds"] = perf_counter()-start
    return output
