"""Explicitly provision the local import workspace once. Never touch the main DB."""
import os
from sqlalchemy import select
from src import database as db
from src.api import workspaces


def prepare():
    os.environ["DB_NAME"] = workspaces.TEST_DB
    engine = db.create_mysql_engine()
    if engine.url.database != workspaces.TEST_DB:
        raise RuntimeError("Expected stockguard_ai_test")
    with db.create_session_factory(engine).begin() as session:
        if session.connection().exec_driver_sql("SELECT DATABASE()").scalar() != workspaces.TEST_DB:
            raise RuntimeError("Unexpected database")
        if workspaces.local_store(session) is None:
            if session.scalar(select(db.Store).where(db.Store.code == workspaces.LOCAL_CODE)):
                raise RuntimeError("Reserved workspace code is unavailable")
            session.add(db.Store(code=workspaces.LOCAL_CODE, name="Mon magasin", is_demo=False))
    engine.dispose()
    print("stockguard_ai_test / LOCAL-IMPORTS OK")


if __name__ == "__main__":
    prepare()
