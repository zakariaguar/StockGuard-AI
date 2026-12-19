"""Rejeu commun sur une trajectoire indépendante de la décision."""
from dataclasses import replace

from src.inventory.projection import project
from src.simulation.comparison import assess, rate


def replay(state, items, plan, reference, budget, options):
    actual = []
    dates = {}
    for r, i in zip(state.products, items, strict=True):
        if (r.item.store, r.item.pid, r.item.origin) != (state.store, i.pid, i.origin) or i.store != state.store:
            raise ValueError("Périmètre de rejeu incohérent.")
        demand = reference[i.pid]
        if len(demand) != state.horizon:
            raise ValueError("Demande incomplète.")
        path = project(i.origin, i.available, demand, [p[:3] for p in r.receipts])
        actual.append(replace(i, days=tuple(path)))
        dates[i.pid] = i.order
    report = assess(state, actual, plan, dates, budget, options)
    report["inputs"] = {r.item.sku: dict(reference=reference[i.pid], decision=[d.demand for d in i.days],
                                        receipts=r.receipts, threshold=r.threshold, reserved=i.reserved)
                        for r, i in zip(state.products, items, strict=True)}
    outages = set()
    for row, i in zip(report["rows"], actual, strict=True):
        path = i.replay(plan[i.pid])
        days = {d.date for d in path if d.lost > 0}
        outages.update(days)
        row.update(short_days=len(days), shortage=int(bool(days)), service=rate(row["sales"], row["demand"]),
                   inventory_value=row["final"]*i.cost/100, supplier=i.supplier, pack=i.pack,
                   capacity=i.capacity, minimum=i.minimum, maximum=i.maximum, price=i.price/100,
                   basket_min=i.minimum_spend/100)
    for key in ("short_days", "shortage", "inventory_value"):
        report["metrics"][key] = sum(row[key] for row in report["rows"])
    report["metrics"]["outage_days"] = len(outages)
    return report
