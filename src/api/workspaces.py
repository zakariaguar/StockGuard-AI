"""A single server-defined, non-UCI workspace for local test installations."""
from sqlalchemy import select

from src.database import Store, DEMO_STORE_CODE

LOCAL_CODE = "LOCAL-IMPORTS"
TEST_DB = "stockguard_ai_test"


def local_store(session):
    if session.get_bind().engine.url.database != TEST_DB:
        return None
    return session.scalar(select(Store).where(
        Store.code == LOCAL_CODE, Store.is_demo.is_(False), Store.owner_user_id.is_(None)))


def allow_switch(session, shop):
    if not ((shop.code == DEMO_STORE_CODE and shop.is_demo) or shop.code == LOCAL_CODE):
        return False
    return local_store(session) is not None
