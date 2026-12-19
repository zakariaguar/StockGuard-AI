"""Contraintes de lots, budget et activation des paniers par fournisseur et date."""
from collections import defaultdict

import pulp as pl


def purchases(model, items, limits, budget):
    quantities, groups = {}, defaultdict(list)
    for i in items:
        if not limits[i.pid]:
            continue
        active = model.add_variable(f"active_{i.pid}", cat="Binary")
        lots = model.add_variable(f"lots_{i.pid}", lowBound=0, cat="Integer")
        q = lots * i.pack
        quantities[i.pid] = q
        model += q >= i.minimum * active
        model += q <= limits[i.pid] * active
        groups[i.group].append(i)
    expense = pl.lpSum(quantities[i.pid]*i.cost for i in items if i.pid in quantities)
    model += expense <= budget
    for n, group in enumerate(groups.values()):
        threshold = group[0].minimum_spend
        if threshold:
            basket = model.add_variable(f"basket_{n}", cat="Binary")
            spend = pl.lpSum(quantities[i.pid]*i.cost for i in group)
            model += spend >= threshold * basket
            model += spend <= min(budget, sum(limits[i.pid]*i.cost for i in group)) * basket
    return quantities, expense


def capped(model, q, cap, upper, label):
    """min(q, cap) exact même en présence d’une marge négative."""
    if cap >= upper:
        return q
    if not cap:
        return 0
    cap = float(cap)
    z = model.add_variable(label, lowBound=0, upBound=cap)
    saturated = model.add_variable("sat_" + label, cat="Binary")
    model += z <= q
    model += z >= q - (upper - cap) * saturated
    model += z >= cap * saturated
    return z
