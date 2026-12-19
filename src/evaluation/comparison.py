"""Décisions indépendantes, puis mesure sur demande commune."""
from time import perf_counter

from src.optimization.objectives import Options
from src.optimization.solver import optimize
from .policies import baseline, greedy
from .simulator import replay

POLICIES = ("P1", "P2", "P3", "H")


def prepare_policies(state, past, closed, policies=POLICIES):
    if not policies or set(policies)-set(POLICIES):
        raise ValueError("Choisir au moins une politique valide.")
    items = tuple(r.item for r in state.products)
    if any(i.store != state.store for i in items):
        raise ValueError("Magasin incohérent.")
    past = past[past.sale_date <= items[0].origin]
    ids = dict(zip(past.sku, past.product_id))
    if any(ids.get(i.sku) != i.pid for i in items):
        raise ValueError("Historique du magasin absent ou incompatible.")
    return {p: baseline(state, past, closed, p == "P1") if p in ("P1", "P2") else items
            for p in policies}


def compare(state, prepared, budget, options=Options(), actual=None, shock=0):
    if actual is not None and shock:
        raise ValueError("Les observations historiques ne peuvent pas être modifiées.")
    if type(budget) is not int or budget < 0 or shock < -100:
        raise ValueError("Budget ou choc invalide.")
    reports = {}
    for p, items in prepared.items():
        start = perf_counter()
        if p == "P3":
            sol = optimize(items, budget, options)
            if sol.plan is None:
                raise ValueError(sol.status+" "+sol.note)
            plan, status, note = sol.plan, sol.status, sol.note
        else:
            plan = greedy(items, budget, p == "P1")
            status, note = "Heuristique", "Paniers contrôlés, sans garantie d’optimalité."
        reference = actual if actual is not None else {
            r.item.pid: [d.demand*(100+shock)/100 for d in r.item.days] for r in state.products}
        report = replay(state, items, plan, reference, budget, options)
        for row in report["rows"]:
            row["source_f2"] = row.pop("forecast")
            row["decision_rule"] = {"P1": "Fixe 28", "P2": "MA7"}.get(p, "F2 + F5")
        report.update(weights=options.weights, status=status, note=note, seconds=perf_counter()-start,
                      strategy=options.strategy, store=state.store, origin=str(items[0].origin),
                      horizon=state.horizon, shock=shock, historical=actual is not None,
                      excluded=dict(state.excluded))
        reports[p] = report
    return reports


def summary(reports):
    return [dict(policy=p, status=r["status"], feasible=r["feasible"], seconds=r["seconds"],
                 **r["metrics"]) for p, r in reports.items()]
