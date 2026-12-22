"""Diagnostics vérifiables, sans attribution causale au seul budget."""
from dataclasses import replace


def explain_plan(i, solution, options, budget, items):
    if solution.plan is None:
        raise ValueError(solution.status)
    q = solution.plan[i.pid]
    limit = solution.limits[i.pid]
    capacity = i.upper() < replace(i, capacity=None).upper()
    if i.lead >= len(i.days):
        label = "Besoin indéterminé, horizon insuffisant"
    elif not i.need:
        label = "Aucune quantité F5 commandable"
    elif i.pid in solution.blocked:
        label = "Minimum du panier fournisseur inaccessible"
    elif capacity and not limit:
        label = "Capacité insuffisante"
    elif not limit:
        label = "Lot ou plafond incompatible"
    elif not q and not i.recoverable and not options.reserve and solution.status == "Optimal":
        label = "Aucune vente récupérable, achat sans gain pour cet objectif"
    elif not q:
        label = "Non retenu dans ce plan sous objectifs et contraintes communs"
    else:
        label = "Entièrement financé" if q == i.need else "Partiellement financé"
    gain = min(q, i.recoverable)
    known = i.lead < len(i.days)
    return dict(headline=label, simple=f"{label}. {q} u. retenues pour {q*i.cost/100:.2f}. "
                f"{gain:.2f} u. supplémentaires servies. Marge supplémentaire {gain*(i.price-i.cost)/100:.2f}.",
                technique="Gain = min(quantité, pertes récupérables dès réception). Marge = gain × (prix − coût). "
                          "Panier par fournisseur et date. Une exclusion ne prouve pas que le budget est seul en cause.",
                strategy=options.strategy, weights=options.weights, status=solution.status, budget=budget/100,
                need=i.need if known else None, eligible=limit, selected=q, rejected=i.need-q if known else None,
                priority=i.priority, pack=i.pack, supplier=i.supplier, minimum_spend=i.minimum_spend/100,
                basket=sum(j.cost*solution.plan[j.pid] for j in items if j.group == i.group)/100,
                capacity_limited=capacity, incremental_sales=gain, margin=gain*(i.price-i.cost)/100,
                cost=i.cost/100, price=i.price/100, spend=i.cost*q/100)
