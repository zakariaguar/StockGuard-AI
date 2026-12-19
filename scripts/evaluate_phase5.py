"""Analyse en lecture seule des dernières séries F2H du magasin de test."""
from collections import Counter
from dataclasses import replace

from sqlalchemy import select

from src.database import DEMO_STORE_CODE, Store, create_mysql_engine, create_session_factory
from src.inventory.service import analyze
from src.utils.config import get_database_config


def main():
    engine = create_mysql_engine(replace(get_database_config(), database="stockguard_ai_test"))
    with create_session_factory(engine)() as session:
        if session.connection().exec_driver_sql("SELECT DATABASE()").scalar_one() != "stockguard_ai_test":
            raise RuntimeError("Base de test requise.")
        store_id = session.scalar(select(Store.id).where(Store.code == DEMO_STORE_CODE))
        for horizon in (7, 14, 30):
            rows, paths = analyze(session, store_id, horizon)
            valid = [r for r in rows if r["run"]]
            print(horizon, "jours", len(paths), "produits analysés sur", len(rows))
            if not valid:
                print("Prévisions absentes. Lancer F2 sur la base de test.")
                continue
            for key in ("origin", "run", "risk", "surplus_risk", "reliability"):
                print(key, dict(Counter(r[key] for r in valid)))
            for key in ("empty", "low", "excess", "order_qty"):
                print("Produits", key, sum(bool(r[key]) for r in valid))
            print("Quantités indéterminées", sum(r["order_qty"] is None for r in valid))
            print("À commander à la référence", sum(r["order_date"] == r["origin"] for r in valid))
            for key in ("lost", "excess", "capital", "total_value", "order_qty", "incoming"):
                values = [r[key] for r in valid if r[key] is not None]
                print("Total", key, sum(values) if values else "indisponible")


if __name__ == "__main__":
    main()
