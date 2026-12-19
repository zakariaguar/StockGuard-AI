"""Variation d’un seul facteur, autres variations à zéro."""
from dataclasses import replace
from time import perf_counter

from src.optimization.objectives import Options
from .engine import serializable, solve_case
from .scenario import Scenario
from .transform import adjust, transform


LEVELS = {"demand": (-20, -10, 0, 10, 20, 30), "budget": (-50, -40, -20, 0, 20),
          "delay": (0, 2, 5, 10), "cost": (-10, 0, 10, 15, 25)}


def sweep(state, factor, budget=350000, options=Options(), timeout=30, levels=None, scope=Scenario()):
    values = LEVELS.get(factor) if levels is None else levels
    if factor not in LEVELS or not values or len(values) > 10:
        raise ValueError("Choisir un facteur et 1 à 10 niveaux.")
    base = replace(scope, demand=0, delay=0, cost=0, budget=0)
    rows = []
    for level in values:
        tick = perf_counter()
        sc = replace(base, **{factor: level})
        items = transform(state, sc)
        value = adjust(budget, sc.budget)
        result, _ = solve_case(state, items, value, options, timeout)
        rows.append(dict(level=level, status=result["status"], solver=result["solver"],
                         seconds=perf_counter()-tick, **result["metrics"]))
    return serializable(rows)
