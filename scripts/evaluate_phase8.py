"""Reproduction F8/F9. Lecture sur la seule base d’intégration, JSON sur stdout."""
import json
from dataclasses import replace
from pathlib import Path
import sys
from time import perf_counter

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.database import create_mysql_engine, create_session_factory, Store, DEMO_STORE_CODE
from src.evaluation.backtesting import history_state, observations, windows
from src.evaluation.comparison import prepare_policies, compare
from src.forecasting.service import load_store_sales_dataframe, DEMO_UCI_CLOSED_WEEKDAYS
from src.simulation.snapshot import capture
from src.utils.config import get_database_config


def evaluate():
    start = perf_counter()
    engine = create_mysql_engine(replace(get_database_config(), database="stockguard_ai_test"))
    with create_session_factory(engine)() as s:
        if s.connection().exec_driver_sql("SELECT DATABASE()").scalar() != "stockguard_ai_test":
            raise ValueError("Base de test requise.")
        sid = s.scalar(select(Store.id).where(Store.code == DEMO_STORE_CODE))
        df, _ = load_store_sales_dataframe(s, sid)
        state = capture(s, sid, 30)
        if len(state.products) != 35 or len(df) != 19630:
            raise ValueError("Démonstration incomplète sur la base de test.")
        closed = tuple(DEMO_UCI_CLOSED_WEEKDAYS)
        prepared = prepare_policies(state, df, closed)
        out = {"warning": "WAPE global UCI phase 4 de 85,01 %. Projections simulées."}
        for amount in (1750, 3500, 5250, 7000):
            for shock in (0, 30):
                out[f"projection-{amount}-{shock}"] = compare(state, prepared, amount*100, shock=shock)
        out["projection_seconds"] = perf_counter()-start
        for origin in windows(df, 30, max(df.sale_date), 2, closed):
            tick = perf_counter()
            snap, past = history_state(df, sid, origin, 30, closed)
            plans = prepare_policies(snap, past, closed)
            out[str(origin)] = compare(snap, plans, 350000, actual=observations(df, snap, closed))
            out[f"time-{origin}"] = perf_counter()-tick
        from src.explainability.service import explain
        from src.explainability.counterfactual import ACTIONS
        tick = perf_counter()
        example = next(r.item.sku for r in state.products if r.item.need)
        out["examples"] = explain(s, sid, example, action=ACTIONS[0])
        out["example_seconds"] = perf_counter()-tick
    out["total_seconds"] = perf_counter()-start
    return out


if __name__ == "__main__":
    print(json.dumps(evaluate(), default=str, ensure_ascii=True))
