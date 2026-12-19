"""Transformations sans mutation du calendrier ou des prix de référence."""
from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP

from src.inventory.projection import DAY, Policy, project
from src.inventory.replenishment import recommend


def adjust(cents, pct):
    return int((Decimal(cents)*(100+pct)/100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def transform(state, scenario):
    scenario.check(state)
    result = []
    for r in state.products:
        i = r.item
        if i.store != state.store or len(i.days) != state.horizon:
            raise ValueError("Instantané incohérent.")
        scope = ((not scenario.skus or i.sku in scenario.skus)
                 and (scenario.category is None or scenario.category == r.category))
        selected = scope and (scenario.supplier is None or scenario.supplier == i.supplier)
        end = scenario.last or state.horizon
        demand = [d.demand*(100+scenario.demand)/100 if selected and scenario.first <= t <= end else d.demand
                  for t, d in enumerate(i.days, 1)]
        receipts = []
        for ref, dt, qty, supplier in r.receipts:
            if scope and scenario.existing and (scenario.supplier is None or scenario.supplier == supplier):
                dt += scenario.delay*DAY
            receipts.append((ref, dt, qty))
        days = tuple(project(i.origin, i.available, demand, receipts))
        lead = i.lead + (scenario.delay if selected and scenario.future else 0)
        cost = adjust(i.cost, scenario.cost) if selected else i.cost
        if cost <= 0:
            raise ValueError(f"{i.sku} : coût arrondi nul, revoir la variation.")
        rec = recommend(i.origin, i.available, days, i.safety, lead, i.minimum, i.maximum,
                        i.capacity, i.reserved, Policy())
        # Une fenêtre trop courte interdit un nouvel achat dans F6. Le besoin reste inconnu dans les KPI.
        result.append(replace(i, days=days, lead=lead, cost=cost, need=rec["order_qty"] or 0,
                              order=rec["order_date"]))
    return tuple(result)
