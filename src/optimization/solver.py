"""Deux passes HiGHS sous une limite temporelle commune."""
from dataclasses import dataclass
from math import isfinite
from time import perf_counter

import pulp as pl

from .model import build, eligibility
from .objectives import Options, components
from .validation import integer, validate


@dataclass
class Solution:
    status: str
    plan: dict | None
    seconds: float
    note: str
    limits: dict
    blocked: set
    solve_seconds: float = 0.0


def optimize(items, budget, options=Options(), timeout=30, *, force=None):
    start = perf_counter()
    solve_seconds = 0.0
    if type(budget) is not int or not 0 <= budget < 10**14 or not isfinite(timeout) or timeout <= 0:
        raise ValueError("Budget en centimes ou temps limite invalide.")
    limits, blocked = eligibility(items)

    def finish(status, plan, note):
        if plan is not None:
            validate(items, plan, budget)
        return Solution(status, plan, perf_counter()-start, note, limits, blocked, solve_seconds)

    zero = {i.pid: 0 for i in items}
    if force is not None and (not limits.get(force) or not budget):
        return finish("Irréalisable", None, "Inclusion impossible avec ces bornes ou ce budget.")
    if not any(limits.values()):
        return finish("Aucun éligible", zero, "Aucun lot finançable dans les bornes F5 et fournisseur.")
    if not budget:
        return finish("Budget nul", zero, "Seul le plan sans achat est possible.")
    model, qty, spend, score, scales = build(items, limits, budget, options)

    if force is not None:
        model += qty[force] >= 1

    def evaluate(plan):
        return sum(float(x)*factor for i in items for x, factor in
                   zip(components(i, plan[i.pid], options), scales))

    def solve():
        remaining = timeout - (perf_counter()-start)
        if remaining <= 0:
            return "TimeLimit", None
        nonlocal solve_seconds
        tick = perf_counter()
        try:
            stats = model.solve(pl.HiGHS(msg=False, timeLimit=remaining, gapRel=0, gapAbs=0))
        finally:
            solve_seconds += perf_counter() - tick
        state = stats.status.name
        if not stats.has_solution or state in ("Infeasible", "Unbounded", "NumericalError"):
            return state, None
        candidate = zero | {pid: integer(x.value()) for pid, x in qty.items()}
        validate(items, candidate, budget)
        if force is not None and not candidate[force]:
            raise ValueError("Inclusion non respectée.")
        return state, candidate

    incumbent = None
    try:
        state, first = solve()
        if first is None:
            if state == "Infeasible" and force is not None:
                return finish("Irréalisable", None, "Inclusion forcée incompatible avec les contraintes.")
            if state == "Infeasible":
                return finish("Irréalisable", None, "HiGHS signale une incompatibilité. Vérifier bornes et lots. "
                              "Le plan nul devrait rester admissible avec les contraintes standard.")
            return finish("Sans solution validée", None, state)
        if state != "Optimal":
            return finish("Réalisable", first, f"Première passe {state}, optimalité non démontrée.")
        incumbent = first
        optimum = evaluate(first)
        model += score >= optimum - 1e-7
        model.setObjective(-spend)
        state, second = solve()
        if second is None or evaluate(second) < optimum - 1e-7:
            return finish("Réalisable", first, f"Premier objectif résolu, départage non validé ({state}).")
        if state != "Optimal":
            best = min((first, second), key=lambda p: sum(i.cost*p[i.pid] for i in items))
            return finish("Réalisable", best, f"Départage interrompu ({state}).")
        return finish("Optimal", second, "Deux passes HiGHS optimales aux tolérances numériques.")
    except Exception as exc:
        return finish("Réalisable" if incumbent else "Erreur solveur", incumbent,
                      f"Échec de résolution ou du contrôle ({type(exc).__name__}).")
