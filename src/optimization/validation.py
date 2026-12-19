"""Contrôle indépendant du programme linéaire par rejeu des flux F3."""
from collections import defaultdict
from math import isfinite


def integer(x):
    if x is None or not isfinite(x) or abs(x-round(x)) > 1e-6:
        raise ValueError("Solution non entière ou absente.")
    return int(round(x))


def validate(items, plan, budget):
    if set(plan) != {i.pid for i in items}:
        raise ValueError("Périmètre incorrect.")
    spend = defaultdict(int)
    for i in items:
        q = plan[i.pid]
        if (type(q) is not int or not 0 <= q <= i.need or q % i.pack
                or (q and q < i.minimum) or (i.maximum is not None and q > i.maximum)):
            raise ValueError("Lot, besoin ou quantité hors limites.")
        if q and (not i.arrival or i.arrival > i.days[-1].date or i.order < i.origin):
            raise ValueError("Réception impossible.")
        path = i.replay(q)
        previous = i.available
        for base, new in zip(i.days, path, strict=True):
            if i.capacity is not None and previous + i.reserved + new.incoming > i.capacity:
                raise ValueError("Capacité dépassée.")
            if q and new.date < i.arrival and base != new:
                raise ValueError("Effet avant livraison.")
            previous = new.remaining
        gain = sum(a.lost-b.lost for a, b in zip(i.days, path, strict=True))
        if gain != min(q, i.recoverable):
            raise ValueError("Ventes supplémentaires incohérentes.")
        spend[i.group] += q*i.cost
    if sum(spend.values()) > budget:
        raise ValueError("Budget dépassé.")
    if any(0 < spend[i.group] < i.minimum_spend for i in items):
        raise ValueError("Minimum fournisseur non respecté.")
