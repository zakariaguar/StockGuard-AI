"""F4 : valorisation au coût d’achat, hors livraisons futures."""
from math import ceil


def overstock(on_hand, reserved, cost, days, safety, threshold, policy):
    available = on_hand - reserved
    rate = sum(x.demand for x in days) / len(days)
    target = safety + ceil(rate * (policy.cover_days or threshold))
    excess = max(0, available - target)
    level = "Normal"
    if excess:
        ratio = available / target if target else float("inf")
        level = ("Critique" if ratio >= policy.critical_ratio else
                 "Élevé" if ratio >= policy.high_ratio else "Faible")
    return dict(coverage=round(available / rate, 2) if rate else None,
                zero_demand=not rate, target=target, excess=excess, capital=excess * cost,
                total_value=on_hand * cost, surplus_risk=level)
