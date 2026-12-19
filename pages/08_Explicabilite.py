from pathlib import Path
import sys

import streamlit as st
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.database import Product, create_mysql_engine, create_session_factory
from src.evaluation.ui import controls, serialize
from src.explainability.service import explain
from src.explainability.counterfactual import ACTIONS


def render(s):
    st.title("Comprendre une décision")
    store, h, budget, options = controls(s)
    skus = list(s.scalars(select(Product.sku).where(Product.store_id == store.id,
                                                   Product.is_active.is_(True)).order_by(Product.sku)))
    if not skus:
        raise ValueError("Importer des produits dans ce magasin.")
    sku = st.selectbox("Produit", skus)
    action = st.selectbox("Expérience", [None, *ACTIONS], format_func=lambda x: x or "Plan seul")
    level = st.radio("Niveau", ["Simple", "Technique"], horizontal=True)
    key = (store.id, sku, h, budget, options, action)
    if st.button("Expliquer", type="primary"):
        st.session_state.pop("f8", None)
        with st.spinner("Vérification du modèle et calcul du plan…"):
            data = explain(s, store.id, sku, h, budget, options, action)
            st.session_state.f8 = (key, data)
    old, data = st.session_state.get("f8", (None, None))
    if key != old:
        return
    st.caption(f"État au {data['origin']} · {data['run'] or 'sans prévision'}")
    if data.get("error"):
        st.warning(data["error"])
    for section in ("Prévision", "Stocks", "Commande", "Optimisation"):
        if section in data:
            st.subheader(section)
            block = data[section]
            st.write(block["simple"])
            if level == "Technique":
                st.write(block.get("technique", ""))
                if "daily" in block:
                    st.dataframe(block["daily"])
                st.json(serialize({k: v for k, v in block.items() if k != "daily"}))
    if "Expérience" in data:
        st.subheader(action)
        exp = data["Expérience"]
        for col, k, label in zip(st.columns(2), ("before", "after"), ("Initial", "Modifié")):
            x = exp[k]
            col.metric(label+" · unités", x.get("selected", "—"))
            col.write(x["status"])
            if "metrics" in x:
                col.write(f"Dépenses {x['metrics']['spent']:.2f} · marge {x['metrics']['margin']:.2f}")
            else:
                col.warning(x["note"])
        if level == "Technique":
            st.json(serialize(exp))
    st.download_button("Exporter les explications", serialize(data), "explications.json", "application/json")


try:
    with create_session_factory(create_mysql_engine())() as session:
        render(session)
except ValueError as exc:
    st.warning(str(exc))
except SQLAlchemyError:
    st.error("Accès au magasin impossible. Vérifier la connexion.")
