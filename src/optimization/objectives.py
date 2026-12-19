"""Objectifs incrémentaux. Les constantes du scénario sans achat sont omises."""
from dataclasses import dataclass
from decimal import Decimal

import pulp as pl

from .constraints import capped


@dataclass(frozen=True)
class Options:
    strategy: str = "D"
    weights: tuple = (40, 35, 25)
    priorities: tuple = (1, 2, 3, 4, 5)
    reserve: int = 0

    def __post_init__(self):
        if self.strategy not in ("A", "B", "C", "D"):
            raise ValueError("Stratégie inconnue.")
        if len(self.weights) != 3 or sum(self.weights) != 100 or min(self.weights) < 0:
            raise ValueError("Trois poids positifs ou nuls totalisant 100 % sont requis.")
        if (len(self.priorities) != 5 or min(self.priorities) <= 0 or
                any(type(x) is not int for x in (*self.priorities, *self.weights, self.reserve))
                or not 0 <= self.reserve <= 100):
            raise ValueError("Paramètres de priorité invalides.")


def components(i, q, options):
    sales = min(Decimal(q), i.recoverable)
    restored = min(Decimal(q) - sales, max(Decimal(0), i.safety - i.days[-1].remaining))
    priority = options.priorities[i.priority-1]
    return ((i.price-i.cost)*sales, sales, priority*(sales + restored*options.reserve/100))


def coefficients(items, limits, options):
    if options.strategy != "D":
        return tuple(float(options.strategy == k) for k in "ABC")
    amplitudes = [sum(abs(components(i, limits[i.pid], options)[k]) for i in items) for k in range(3)]
    # Mise à l’échelle commune pour la stabilité des contraintes du second passage.
    return tuple(10000*w/float(a) if a else 0 for w, a in zip(options.weights, amplitudes))


def expression(model, items, q, limits, options, coeff):
    a, b, c = coeff
    terms = []
    for i in items:
        if i.pid not in q:
            continue
        p = c * options.priorities[i.priority-1]
        qty, upper = q[i.pid], limits[i.pid]
        u = i.recoverable
        sales = capped(model, qty, u, upper, f"sales_{i.pid}")
        terms.append(sales * (a*(i.price-i.cost) + b + p))
        deficit = max(Decimal(0), i.safety - i.days[-1].remaining)
        if p and options.reserve and deficit:
            covered = capped(model, qty, u+deficit, upper, f"covered_{i.pid}")
            terms.append((covered-sales) * (p*options.reserve/100))
    return pl.lpSum(terms)
