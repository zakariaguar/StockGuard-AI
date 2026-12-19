"""Affichage commun des analyses F3, F4 et F5."""
from dataclasses import asdict

import pandas as pd
import plotly.graph_objects as go
from sqlalchemy import select
import streamlit as st

from src.database import (DEMO_STORE_CODE, Store, create_mysql_engine,
                          create_session_factory, session_scope)
from .projection import Policy
from .service import analyze, record


LABELS = dict(sku="SKU", name="Produit", available="Disponible", risk="Risque rupture",
              empty="Épuisement estimé", delay="Jours avant rupture", low="Sous sécurité",
              lost="Demande non satisfaite", incoming="Réceptions", safety="Sécurité",
              lead="Délai (j)", surplus_risk="Risque surstock", coverage="Couverture (j)",
              zero_demand="Demande nulle", target="Cible de couverture", excess="Excédent",
              capital="Capital excédentaire", total_value="Valeur totale", position="Position à délai",
              rop="Point de commande", order_date="Commander le", order_qty="Quantité proposée",
              order_target="Cible à réception", reason="Justification", reliability="Fiabilité",
              mae="MAE", rmse="RMSE", wape="WAPE (%)", run="Exécution", model="Modèle",
              origin="Référence", horizon="Horizon (j)")
COLUMNS = {
    3: ["risk", "empty", "delay", "low", "lost", "safety", "incoming", "lead"],
    4: ["surplus_risk", "coverage", "zero_demand", "target", "excess", "capital", "total_value"],
    5: ["risk", "order_date", "order_qty", "rop", "position", "order_target", "lead", "safety"],
}


@st.cache_resource
def factory():
    return create_session_factory(create_mysql_engine())


def render(feature):
    title = {3: "Ruptures de stock", 4: "Surstock", 5: "Réapprovisionnement"}[feature]
    st.set_page_config(page_title=title + " — StockGuard AI", layout="wide")
    st.title(f"{title} (F{feature})")
    st.caption("Démo UCI · ventes observées, stocks, coûts et commandes simulés. "
               "Estimations à confirmer, sans probabilité de rupture. WAPE global de test F2 de 85,01 %.")
    horizon = st.selectbox("Horizon (jours)", [7, 14, 30], index=2)
    with st.expander("Seuils et hypothèses"):
        a, b, c = st.columns(3)
        critical = a.number_input("Critique sous (jours inclus)", 0, 30, 2)
        warning = b.number_input("Élevé sous (jours inclus)", 0, 90, 7)
        review = c.number_input("Revue (jours)", 1, 30, 7)
        cover = a.number_input("Couverture cible (0 = produit)", 0, 3650, 0)
        high = b.number_input("Surstock élevé (× cible)", 1.0, 20.0, 1.25)
        severe = c.number_input("Surstock critique (× cible)", 1.0, 20.0, 2.0)
        limit = a.number_input("Alerte WAPE (%)", 1, 1000, 50)
        st.caption("Réceptions avant ventes. Commande en fin de journée, disponible après le délai complet. "
                   "Couverture non définie si la demande est nulle. La cible de couverture extrapole "
                   "la moyenne prévue. Les montants sont exprimés au coût simulé, sans conversion.")
    try:
        policy = Policy(critical, warning, review, cover or None, high, severe, limit / 100)
        sf = factory()
        with session_scope(sf) as s:
            store = s.scalar(select(Store).where(Store.code == DEMO_STORE_CODE))
            if not store:
                st.warning("Charger le magasin de démonstration dans F1.")
                return
            rows, paths = analyze(s, store.id, horizon, policy)
    except ValueError as exc:
        st.warning(str(exc))
        return
    if not rows:
        st.info("Aucun produit actif.")
        return
    st.caption(f"Stock au {rows[0]['origin']} · {len(paths)} produits exploitables sur {len(rows)}. "
               "Seules les séries F2H complètes sont utilisées. Relancer F2 pour les séries manquantes.")
    risk = "surplus_risk" if feature == 4 else "risk"
    left, right = st.columns(2)
    skus = left.multiselect("Produits", [r["sku"] for r in rows])
    levels = right.multiselect("Criticité", ["Normal", "Faible", "Élevé", "Critique", "Indisponible"])
    filtered = [r for r in rows if (not skus or r["sku"] in skus) and (not levels or r[risk] in levels)]
    if not filtered:
        st.info("Aucun résultat avec ces filtres.")
        return
    valid = [r for r in filtered if r["run"]]
    a, b, c = st.columns(3)
    a.metric("Produits analysés", len(valid))
    b.metric("Critiques", sum(r[risk] == "Critique" for r in valid) if valid else "—")
    field, label = {3: ("lost", "Unités potentiellement perdues"), 4: ("capital", "Capital excédentaire"),
                    5: ("order_qty", "Unités proposées")}[feature]
    values = [r[field] for r in valid if r[field] is not None]
    c.metric(label, f"{sum(values):,.2f}" if values else "—")
    if any(r[risk] == "Critique" for r in valid):
        st.error("Risque critique estimé. Vérifier les stocks et livraisons.")
    if any(r["reliability"] != "Sous le seuil" for r in filtered):
        st.warning("Certaines prévisions sont fragiles ou indisponibles. Vérification humaine nécessaire.")
    cols = ["sku", "name", "available"] + COLUMNS[feature] + [
        "reliability", "mae", "rmse", "wape", "reason", "model", "origin", "horizon", "run"]
    frame = pd.DataFrame(filtered).reindex(columns=cols)
    frame["wape"] = (pd.to_numeric(frame.wape) * 100).round(2)
    frame = frame.rename(columns=LABELS)
    st.dataframe(frame, hide_index=True, width="stretch")
    export = frame.map(lambda v: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v)
    st.download_button("Exporter le tableau CSV", export.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       file_name=f"stockguard_F{feature}.csv", mime="text/csv")
    if valid:
        sku = st.selectbox("Projection détaillée", [r["sku"] for r in valid])
        item = next(r for r in valid if r["sku"] == sku)
        if feature == 5:
            st.info(item["reason"])
        daily = pd.DataFrame([asdict(d) for d in paths[sku]])
        fig = go.Figure()
        fig.add_scatter(x=[item["origin"], *daily.date], y=[item["available"], *daily.remaining],
                        name="Disponible projeté", line_color="#0F766E", mode="lines+markers")
        fig.add_bar(x=daily.date, y=daily.incoming, name="Réceptions", marker_color="#2563EB")
        fig.add_bar(x=daily.date, y=daily.lost, name="Non satisfait", marker_color="#DC2626")
        fig.add_hline(y=item["safety"], line_dash="dot", annotation_text="Sécurité")
        if feature == 4:
            fig.add_hline(y=item["target"], annotation_text="Cible", line_color="#D97706")
        fig.update_layout(hovermode="x unified", yaxis_title="Unités", height=410)
        st.plotly_chart(fig, width="stretch")
        with st.expander("Projection quotidienne sans nouvelle commande"):
            st.dataframe(daily.rename(columns=dict(date="Date", incoming="Réceptions", demand="Prévision",
                                                   remaining="Disponible", lost="Non satisfait")), hide_index=True)
    if st.button("Enregistrer les alertes F3–F5 des produits filtrés", type="primary"):
        with session_scope(sf) as s:
            count = record(s, store.id, filtered)
        st.success(f"{count} nouvelles alertes. Aucune commande fournisseur créée.")
