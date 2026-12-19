"""Expériences sur une seule lecture cohérente de stockguard_ai_test."""
from dataclasses import replace
from time import perf_counter
import json

from sqlalchemy import select

from src.database import DEMO_STORE_CODE, Store, create_mysql_engine, create_session_factory
from src.simulation.engine import run
from src.simulation.scenario import EXPERIMENTS
from src.simulation.sensitivity import LEVELS, sweep
from src.simulation.snapshot import capture
from src.utils.config import get_database_config


def evaluate():
    start = perf_counter()
    engine = create_mysql_engine(replace(get_database_config(), database="stockguard_ai_test"))
    with create_session_factory(engine)() as session:
        if session.connection().exec_driver_sql("SELECT DATABASE()").scalar_one() != "stockguard_ai_test":
            raise RuntimeError("Base dédiée attendue.")
        sid = session.scalar(select(Store.id).where(Store.code == DEMO_STORE_CODE))
        state = capture(session, sid, 30)
    if len(state.products) != 35 or state.excluded:
        raise ValueError("Les 35 références et les séries F2H complètes sont requises.")
    result = dict(read_seconds=perf_counter()-start, runs=sorted({r.item.run for r in state.products}),
                  experiments={}, sensitivity={})
    for code, scenario in EXPERIMENTS.items():
        outcome = run(state, scenario)
        for key in "ABC":
            outcome[key].pop("rows")
        result["experiments"][code] = outcome
    for factor in LEVELS:
        result["sensitivity"][factor] = sweep(state, factor)
    result["total_seconds"] = perf_counter()-start
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
