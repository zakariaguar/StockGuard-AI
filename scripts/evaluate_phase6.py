"""Évaluation F6 sur la démo F2H de stockguard_ai_test, sans écriture."""
from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select

from src.database import DEMO_STORE_CODE, Store, create_mysql_engine, create_session_factory
from src.optimization.metrics import report
from src.optimization.model import eligibility
from src.optimization.objectives import Options
from src.optimization.preparation import prepare
from src.optimization.solver import optimize
from src.utils.config import get_database_config


def main():
    engine = create_mysql_engine(replace(get_database_config(), database="stockguard_ai_test"))
    with create_session_factory(engine)() as s:
        if s.connection().exec_driver_sql("SELECT DATABASE()").scalar_one() != "stockguard_ai_test":
            raise RuntimeError("Base de test requise.")
        sid = s.scalar(select(Store.id).where(Store.code == DEMO_STORE_CODE))
        items, excluded = prepare(s, sid, 30)
    if len(items) != 35 or excluded:
        raise ValueError("Les 35 références et leurs prévisions F2H à 30 jours sont requises.")
    limits, blocked = eligibility(items)
    total = sum(i.cost*limits[i.pid] for i in items)
    print("F5 brut, éligible, unités, bloqués, séries", sum(i.cost*i.need for i in items)/100,
          total/100, sum(limits.values()), [i.sku for i in items if i.pid in blocked], {i.run for i in items})
    print("pct stratégie budget statut temps produits quantité dépense marge ventes pertes épuisements service_pondéré")
    for pct in (25, 50, 75, 100):
        budget = int((Decimal(total)*pct/100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        for strategy in "ABCD":
            options = Options(strategy)
            solution = optimize(items, budget, options)
            if solution.plan is None:
                print(pct, strategy, solution.status, solution.note)
                continue
            result = report(items, budget, options, solution, excluded)
            if pct == 25 and strategy == "A":
                print("Sans achat", result["before"])
            a = result["after"]
            print(pct, strategy, budget/100, solution.status, round(solution.seconds, 3),
                  result["selected"], result["units"], result["spent"],
                  *(round(a[k], 4) for k in ("margin", "sales", "lost", "empty", "priority")), flush=True)
            if solution.status != "Optimal":
                print(solution.note)


if __name__ == "__main__":
    main()
