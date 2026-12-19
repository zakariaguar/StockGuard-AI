from dataclasses import replace

from src.optimization.solver import optimize
from src.simulation.comparison import assess
from src.simulation.scenario import Scenario
from src.simulation.transform import adjust, transform

ACTIONS = ("Budget +10 %", "Priorité +1", "Délai −1 jour", "Inclusion forcée")


def experiment(state, pid, action, budget, options, initial=None):
    items = tuple(r.item for r in state.products)
    if action not in ACTIONS or pid not in {i.pid for i in items}:
        raise ValueError("Expérience ou produit inconnu.")

    def measure(data, amount, sol):
        if sol.plan is None:
            return dict(status=sol.status, note=sol.note)
        result = assess(state, data, sol.plan, {i.pid: i.order for i in data}, amount, options, sol)
        i = next(x for x in data if x.pid == pid)
        return dict(status=sol.status, selected=sol.plan[pid], lead=i.lead, priority=i.priority,
                    arrival=i.arrival if sol.plan[pid] else None, metrics=result["metrics"],
                    quantities={x.sku: sol.plan[x.pid] for x in data})

    base = measure(items, budget, initial or optimize(items, budget, options))
    force = None
    if action == ACTIONS[0]:
        budget = adjust(budget, 10)
    elif action == ACTIONS[1]:
        items = tuple(replace(i, priority=min(5, i.priority+1)) if i.pid == pid else i for i in items)
    elif action == ACTIONS[2]:
        products = tuple(replace(r, item=replace(r.item, lead=max(0, r.item.lead-1)))
                         if r.item.pid == pid else r for r in state.products)
        items = transform(replace(state, products=products), Scenario())
    else:
        force = pid
    after = measure(items, budget, optimize(items, budget, options, force=force))
    return dict(action=action, before=base, after=after)
