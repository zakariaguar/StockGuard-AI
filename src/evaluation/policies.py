"""Politiques de référence et allocation gloutonne par panier daté."""
from collections import defaultdict
from dataclasses import replace
from math import ceil

from src.forecasting.models import recursive_moving_average
from src.inventory.projection import DAY, Policy, project
from src.inventory.replenishment import recommend
from src.optimization.model import eligibility
from src.optimization.validation import validate
from .backtesting import calendar


def baseline(state, past, closed, manual):
    items = []
    for r in state.products:
        i = r.item
        sales = calendar(past, i.sku, closed, i.origin).quantity_sold.dropna().tolist()
        if not sales:
            raise ValueError(f"{i.sku} sans historique exploitable.")
        if manual:
            rate = sum(sales[-28:])/min(28, len(sales))*(7-len(closed))/7
            forecast = [rate]*state.horizon
        else:
            values = iter(recursive_moving_average(sales, state.horizon))
            forecast = [0 if d.date.weekday() in closed else round(next(values), 4) for d in i.days]
        path = tuple(project(i.origin, i.available, forecast, [p[:3] for p in r.receipts]))
        if manual:
            threshold = i.safety+ceil(rate*i.lead)
            levels = [i.available]+[d.remaining for d in path]
            t = next((k for k in range(state.horizon-i.lead)
                      if levels[k]+sum(d.incoming for d in path[k:k+i.lead]) <= threshold), None)
            order = i.origin+t*DAY if t is not None else None
            need = max(i.minimum, ceil(7*rate/i.pack)*i.pack) if order else 0
        else:
            rec = recommend(i.origin, i.available, path, i.safety, i.lead, i.minimum,
                            i.maximum, i.capacity, i.reserved, Policy())
            need, order = rec["order_qty"] or 0, rec["order_date"]
        items.append(replace(i, days=path, need=need, order=order))
    return tuple(items)


def greedy(items, budget, manual=False):
    limits, _ = eligibility(items)
    groups = defaultdict(list)
    plan = {i.pid: 0 for i in items}

    def rank(i):
        if manual:
            return i.order, -i.priority, i.sku
        return i.order, -i.priority, -i.recoverable/i.cost, i.sku

    for i in sorted((i for i in items if limits[i.pid]), key=rank):
        groups[i.group].append(i)
    left = budget
    for group in groups.values():
        basket, spend = {}, 0
        for i in group:
            q = min(limits[i.pid], (left-spend)//i.cost//i.pack*i.pack)
            if q >= i.minimum:
                basket[i.pid] = q
                spend += q*i.cost
        if spend >= group[0].minimum_spend:
            plan.update(basket)
            left -= spend
    validate(items, plan, budget)
    return plan
