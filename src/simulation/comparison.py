"""Rejeu journalier des décisions et écarts sur une population commune."""
from collections import defaultdict
from decimal import Decimal
from dataclasses import replace
from time import perf_counter

from src.inventory.overstock import overstock
from src.inventory.projection import Policy
from src.inventory.stockout import stockout


def rate(x, y):
    return float(100*x/y) if y else None


def assess(state, conditions, plan, orders, budget, options, solution=None):
    tick = perf_counter()
    rows, violations = [], []
    baskets = defaultdict(int)
    limits = {}
    spent = 0
    weighted = possible = Decimal(0)
    for r, i in zip(state.products, conditions, strict=True):
        base = r.item
        q = plan[i.pid]
        order = orders[i.pid] if q else None
        decision = replace(i, order=order)
        if q and (q < i.minimum or q % i.pack or (i.maximum is not None and q > i.maximum)):
            violations.append(f"{i.sku} : lot ou plafond contractuel.")
        if not decision.fits(q):
            violations.append(f"{i.sku} : capacité dépassée.")
        if q:
            baskets[decision.group] += q*i.cost
            limits[decision.group] = i.minimum_spend
        spent += q*i.cost
        path = decision.replay(q)
        risk = stockout(i.origin, i.available, path, i.safety, i.lead, Policy())
        demand = sum(d.demand for d in path)
        sold = demand-risk["lost"]
        # Les ventes du stock et des réceptions engagées passent en premier.
        added_sales = sum(d.lost for d in i.days)-risk["lost"]
        margin = (sold*(i.price-base.cost) - added_sales*(i.cost-base.cost))/100
        weight = options.priorities[i.priority-1]
        weighted += sold*weight
        possible += demand*weight
        final = path[-1].remaining
        surplus = overstock(final+i.reserved, i.reserved, Decimal(base.cost)/100,
                            path, i.safety, r.threshold, Policy())
        current = overstock(i.available+i.reserved, i.reserved, Decimal(base.cost)/100,
                            path, i.safety, r.threshold, Policy())
        late = bool(q and decision.arrival > path[-1].date)
        leftover = 0 if late else q-added_sales
        capital = surplus["capital"] + Decimal(min(leftover, surplus["excess"]))*(i.cost-base.cost)/100
        rows.append(dict(sku=i.sku, forecast=i.run, reliability=i.reliability,
                         wape=float(i.wape)*100 if i.wape is not None else None,
                         demand=demand, sales=sold, lost=risk["lost"], empty=int(risk["empty"] is not None),
                         date=str(risk["empty"] or ""), risk=risk["risk"], below=int(final < i.safety),
                         low=int(risk["low"] is not None), initial=i.available, final=final, safety=i.safety,
                         incoming=sum(d.incoming for d in i.days), lead=i.lead, priority=i.priority,
                         surplus=int(surplus["excess"] > 0), excess=surplus["excess"], capital=capital,
                         current_excess=current["excess"], current_capital=current["capital"],
                         recommended=i.need if i.lead < state.horizon else None, unknown=int(i.lead >= state.horizon),
                         required=Decimal(i.need*i.cost)/100 if i.lead < state.horizon else None,
                         qty=q, selected=int(q > 0), order=str(order or ""), arrival=str(decision.arrival or ""),
                         late=int(late), purchase=i.cost/100, spent=q*i.cost/100, revenue=sold*i.price/100,
                         margin=margin))
    if spent > budget:
        violations.append(f"Dépassement de {(spent-budget)/100:.2f} du budget simulé.")
    for group, value in baskets.items():
        if value < limits[group]:
            violations.append(f"Fournisseur {group[0]} le {group[1]} : {value/100:.2f} sous {limits[group]/100:.2f}.")
    keys = ("demand sales lost empty below low initial final incoming surplus excess capital current_excess "
            "current_capital recommended required unknown qty selected late revenue margin").split()
    totals = {}
    for k in keys:
        values = [r[k] for r in rows if r[k] is not None]
        totals[k] = sum(values) if values else None
    totals.update(service=rate(totals["sales"], totals["demand"]), priority=rate(weighted, possible),
                  budget=budget/100, spent=spent/100, remaining=(budget-spent)/100, use=rate(spent, budget))
    return dict(metrics=totals, rows=rows, feasible=not violations, violations=violations,
                status=solution.status if solution else "Plan A rejoué",
                note=solution.note if solution else "Quantités et dates initiales maintenues.",
                solver=solution.solve_seconds if solution else 0,
                seconds=perf_counter()-tick + (solution.seconds if solution else 0))


def differences(before, after):
    result = {}
    for key, old in before.items():
        new = after[key]
        gap = new-old if old is not None and new is not None else None
        result[key] = dict(delta=gap, relative=rate(gap, abs(old)) if old and gap is not None else None,
                           points=gap if key in ("service", "priority", "use") else None)
    return result
