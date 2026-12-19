"""Composants partagés des pages F8 et F9."""
import json

import streamlit as st
from sqlalchemy import select

from src.database import Store, DEMO_STORE_CODE
from src.optimization.objectives import Options
from src.optimization.preparation import cents


def controls(session):
    # Contexte injecté par la session, sans sélecteur de magasins tiers.
    sid = st.session_state.get("store_id")
    store = (session.get(Store, sid) if sid is not None else
             session.scalar(select(Store).where(Store.code == DEMO_STORE_CODE)))
    if not store:
        raise ValueError("Magasin indisponible.")
    st.caption(store.name)
    if store.is_demo:
        st.warning("UCI · WAPE global phase 4 de 85,01 %. Projections fragiles et paramètres simulés.")
    st.caption("Ventes observées potentiellement censurées. Aucune commande réelle.")
    left, middle, right = st.columns(3)
    h = left.selectbox("Horizon en jours", [30, 14, 7])
    budget = cents(middle.number_input("Budget", min_value=0.0, value=3500.0, step=50.0))
    strategy = right.selectbox("Stratégie F6", list("DABC"))
    st.caption("D équilibrée 40/35/25 · A marge · B demande · C priorité")
    return store, h, budget, Options(strategy)


def serialize(data):
    return json.dumps(data, default=str, ensure_ascii=False, indent=2)
