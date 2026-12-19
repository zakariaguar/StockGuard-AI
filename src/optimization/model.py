"""Construction du MILP à partir du même instantané pour tous les budgets."""
from collections import defaultdict

import pulp as pl

from .constraints import purchases
from .objectives import coefficients, expression


def eligibility(items):
    limits, totals, thresholds = {}, defaultdict(int), {}
    scope = {(i.store, i.origin, len(i.days)) for i in items}
    if len(scope) > 1 or len({i.pid for i in items}) != len(items):
        raise ValueError("Magasin, calendrier ou identifiants incohérents.")
    for i in items:
        i.validate()
        if thresholds.setdefault(i.group, i.minimum_spend) != i.minimum_spend:
            raise ValueError("Minimum fournisseur incohérent.")
        limits[i.pid] = i.upper()
        totals[i.group] += limits[i.pid]*i.cost
    blocked = {i.pid for i in items if limits[i.pid] and totals[i.group] < i.minimum_spend}
    for pid in blocked:
        limits[pid] = 0
    return limits, blocked


def build(items, limits, budget, options):
    model = pl.LpProblem("StockGuard", pl.LpMaximize)
    qty, spend = purchases(model, items, limits, budget)
    scales = coefficients(items, limits, options)
    score = expression(model, items, qty, limits, options, scales)
    model += score
    return model, qty, spend, score, scales
