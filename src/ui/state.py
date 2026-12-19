"""Session-local shop and revision. Only the SQL pool is shared."""
import os

import streamlit as st
from sqlalchemy import select

import src.database as db
from src.inventory.projection import Policy


@st.cache_resource
def factory():
    return db.create_session_factory(db.create_mysql_engine())


def invalidate():
    for k in ("f2_results", "f6", "sim_result", "f8", "f9", "snapshot", "sales_frame", "portfolio"):
        st.session_state.pop(k, None)
    st.session_state.revision = st.session_state.get("revision", 0)+1


def active(s):
    sid = st.session_state.get("store_id")
    if sid is not None:
        shop = s.get(db.Store, sid)
    else:
        code = os.getenv("STOCKGUARD_LOCAL_STORE") or db.DEMO_STORE_CODE
        shop = s.scalar(select(db.Store).where(db.Store.code == code))
    if shop is None:
        raise ValueError("store")
    if st.session_state.get("_shop") != shop.id:
        invalidate()
        for key in list(st.session_state):
            if key.startswith(("sim_", "pref_", "plan_", "focus_")):
                del st.session_state[key]
        st.session_state._shop = shop.id
    return shop


def pref(name, default):
    return st.session_state.get("pref_"+name, default)


def policy():
    return Policy(critical_days=pref("critical", 2), warning_days=pref("warning", 7),
                  cover_days=pref("cover", 0) or None, wape_limit=pref("wape", 50)/100)


def memo(name, key, compute):
    scope = (st.session_state.get("_shop"), st.session_state.get("revision", 0), key)
    old, data = st.session_state.get(name, (None, None))
    if old != scope:
        data = compute()
        st.session_state[name] = scope, data
    return data


def sales(s, sid):
    from src.forecasting.service import load_store_sales_dataframe
    return memo("sales_frame", sid, lambda: load_store_sales_dataframe(s, sid))
