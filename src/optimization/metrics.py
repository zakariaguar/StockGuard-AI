"""Indicateurs obtenus en rejouant les mêmes prévisions, sans puis avec achats."""
from decimal import Decimal

from .validation import validate


def summarize(items, plan, options):
    sales = lost = weighted = total_weight = revenue = margin = Decimal(0)
    empty = below = 0
    for i in items:
        days = i.replay(plan[i.pid])
        sold = sum(d.demand-d.lost for d in days)
        sales += sold
        lost += sum(d.lost for d in days)
        revenue += sold*i.price/100
        margin += sold*(i.price-i.cost)/100
        weight = options.priorities[i.priority-1]
        weighted += sold*weight
        total_weight += sum(d.demand for d in days)*weight
        empty += int(not i.available or any(d.remaining == 0 for d in days))
        below += int(days[-1].remaining < i.safety)
    return dict(sales=float(sales), lost=float(lost), revenue=float(revenue), margin=float(margin),
                priority=float(100*weighted/total_weight) if total_weight else None,
                empty=empty, below=below)


def report(items, budget, options, solution, excluded):
    plan = solution.plan
    if plan is None or not items:
        raise ValueError("Aucun résultat exploitable.")
    validate(items, plan, budget)
    cost = sum(i.cost*plan[i.pid] for i in items)
    details = []
    for i in items:
        q = plan[i.pid]
        missing = i.need-q
        after = i.replay(q)
        lost = sum(d.lost for d in after)
        sold = sum(d.demand for d in after)-lost
        note = "Besoin F5 couvert." if i.need else "Aucun achat proposé par F5."
        if i.pid in solution.blocked:
            note = "Montant maximal du panier inférieur au minimum fournisseur à cette date."
        elif i.need and not solution.limits[i.pid]:
            note = "Aucun lot compatible avec les bornes et la capacité."
        elif missing:
            note = f"Arbitrage global {options.strategy}. Reste {missing} u. du besoin F5."
            if i.recoverable <= q:
                note += " Aucune vente supplémentaire estimée au-delà."
            if budget-cost < i.cost*i.pack:
                note += " Solde inférieur au coût d’un conditionnement."
        details.append(dict(pid=i.pid, sku=i.sku, need=i.need, qty=q, missing=missing,
                            cost=q*i.cost/100, priority=i.priority, lead=i.lead,
                            available=i.available, reserved=i.reserved, purchase=i.cost/100, price=i.price/100,
                            unit_margin=(i.price-i.cost)/100, recoverable=float(i.recoverable), order=str(i.order or ""),
                            arrival=str(i.arrival or ""), supplier=i.supplier, minimum=i.minimum,
                            maximum=i.maximum, pack=i.pack, capacity=i.capacity, safety=i.safety,
                            threshold=i.minimum_spend/100, upper=solution.limits[i.pid],
                            reliability=i.reliability, wape=float(i.wape)*100 if i.wape is not None else None,
                            simulated=i.simulated, forecast=i.run, margin=float(sold*(i.price-i.cost)/100),
                            before_lost=float(sum(d.lost for d in i.days)), lost=float(lost), reason=note))
    return dict(origin=str(items[0].origin), horizon=len(items[0].days), store=items[0].store,
                initial=budget/100, spent=cost/100, remaining=(budget-cost)/100,
                use=100*cost/budget if budget else None, selected=sum(q > 0 for q in plan.values()),
                units=sum(plan.values()), need=sum(i.need for i in items),
                missing=sum(i.need-plan[i.pid] for i in items),
                before=summarize(items, dict.fromkeys(plan, 0), options),
                after=summarize(items, plan, options), rows=details, excluded=excluded,
                status=solution.status, seconds=solution.seconds, note=solution.note)
