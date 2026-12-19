"""Projection déterministe par produit, sur des jours calendaires."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

ZERO = Decimal(0)
DAY = timedelta(days=1)


@dataclass(frozen=True)
class Policy:
    critical_days: int = 2
    warning_days: int = 7
    review_days: int = 7
    cover_days: int | None = None
    high_ratio: float = 1.25
    critical_ratio: float = 2
    wape_limit: float = .5

    def __post_init__(self):
        if not (0 <= self.critical_days <= self.warning_days and self.review_days > 0
                and 1 <= self.high_ratio <= self.critical_ratio and self.wape_limit > 0
                and (self.cover_days is None or self.cover_days > 0)):
            raise ValueError("Vérifier l’ordre et la valeur des seuils.")


@dataclass(frozen=True)
class Day:
    date: date
    incoming: int
    demand: Decimal
    remaining: Decimal
    lost: Decimal


def project(origin, available, demand, orders=()):
    """orders contient une ligne (référence, date prévue, quantité) par commande active."""
    if available < 0 or demand is None or not len(demand):
        raise ValueError("Stock invalide ou prévision indisponible.")
    deliveries = defaultdict(int)
    seen = {}
    for ref, eta, qty in orders:
        if ref in seen:
            if seen[ref] != (eta, qty):
                raise ValueError("Commande incohérente.")
            continue
        seen[ref] = (eta, qty)
        if eta > origin:
            deliveries[eta] += qty
    stock = Decimal(available)
    days = []
    for index, value in enumerate(demand, 1):
        if value is None:
            raise ValueError("Prévision incomplète.")
        qty = Decimal(str(value))
        if not qty.is_finite() or qty < 0:
            raise ValueError("Prévision invalide.")
        dt = origin + DAY * index
        net = stock + deliveries[dt] - qty
        stock = max(ZERO, net)
        days.append(Day(dt, deliveries[dt], qty, stock, max(ZERO, -net)))
    return days
