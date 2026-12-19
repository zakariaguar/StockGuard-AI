"""Hypothèses en points de pourcentage entiers et jours calendaires."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    demand: int = 0
    delay: int = 0
    budget: int = 0
    cost: int = 0
    existing: bool = True
    future: bool = True
    first: int = 1
    last: int | None = None
    skus: tuple[str, ...] = ()
    category: str | None = None
    supplier: int | None = None

    @property
    def kind(self):
        kinds = [code for active, code in ((self.demand > 0, "S1"), (self.demand < 0, "S2"),
                 (self.delay, "S3"), (self.budget, "S4"), (self.cost, "S5")) if active]
        return "S6" if len(kinds) > 1 else next(iter(kinds), "E0")

    def check(self, state):
        end = state.horizon if self.last is None else self.last
        for value, lo, hi in ((self.demand, -100, 500), (self.budget, -100, 500),
                              (self.cost, -99, 500), (self.delay, 0, 365),
                              (self.first, 1, state.horizon), (end, 1, state.horizon)):
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError(f"Valeur entière attendue entre {lo} et {hi}.")
        if self.first > end or (self.delay and not (self.existing or self.future)):
            raise ValueError("Période inversée ou retard sans effet sélectionné.")
        if type(self.existing) is not bool or type(self.future) is not bool:
            raise ValueError("Options de retard invalides.")
        if (type(self.skus) is not tuple or sum((bool(self.skus), self.category is not None,
                                                self.supplier is not None)) > 1):
            raise ValueError("Sélectionner un seul périmètre.")
        if self.skus and not set(self.skus) <= {r.item.sku for r in state.products}:
            raise ValueError("Produit absent de la sélection exploitable.")
        if self.category is not None and (not self.category or self.category not in {r.category for r in state.products}):
            raise ValueError("Catégorie inconnue.")
        if self.supplier is not None and self.supplier not in state.suppliers:
            raise ValueError("Fournisseur inconnu.")


EXPERIMENTS = {
    "E0": Scenario(), "E1": Scenario(demand=30), "E2": Scenario(demand=-20),
    "E3": Scenario(delay=5), "E4": Scenario(budget=-40), "E5": Scenario(cost=15),
    "E6": Scenario(demand=30, delay=5, budget=-20, cost=15),
}
