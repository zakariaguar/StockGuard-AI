"""F6 — arbitrage global des recommandations F5."""
from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.database import DEMO_STORE_CODE, Store, create_mysql_engine, create_session_factory, session_scope
from src.optimization.metrics import report
from src.optimization.model import eligibility
from src.optimization.objectives import Options
from src.optimization.preparation import cents, prepare
from src.optimization.service import history, load_plan, save_plan
from src.optimization.solver import optimize

STRATEGIES = {"A": "Marge attendue", "B": "Demande non satisfaite minimale",
              "C": "Produits essentiels", "D": "Équilibrée"}
LABELS = dict(sku="Produit", need="Besoin F5", qty="Retenu", missing="Non financé", cost="Coût",
              available="Disponible", reserved="Réservé", purchase="Coût unitaire", price="Prix de vente",
              unit_margin="Marge unitaire", recoverable="Ventes récupérables", priority="Priorité", lead="Délai (j)", order="Commande F5", arrival="Réception F5",
              supplier="Fournisseur", minimum="Minimum", maximum="Maximum", pack="Lot", capacity="Capacité",
              safety="Sécurité", threshold="Minimum panier", upper="Plafond éligible", reliability="Fiabilité",
              wape="WAPE (%)", simulated="Paramètres simulés", forecast="Prévision", margin="Marge totale",
              before_lost="Non satisfait avant", lost="Non satisfait après", reason="Explication")


@st.cache_resource
def factory():
    return create_session_factory(create_mysql_engine())


def display(data):
    st.subheader(f"{data['status']} · {data['seconds']:.3f} s · {data['origin']} · {data['horizon']} jours")
    st.caption(data["note"])
    if data["status"] not in ("Optimal", "Budget nul"):
        st.warning("Ce résultat ne constitue pas un certificat d’optimalité.")
    if data["excluded"]:
        st.warning("Références hors calcul et hors indicateurs")
        st.write(data["excluded"])
    for group in ((("Budget", "initial"), ("Achats", "spent"), ("Solde", "remaining"), ("Utilisation", "use")),
                  (("Produits retenus", "selected"), ("Besoin F5", "need"), ("Unités", "units"), ("Non financé", "missing"))):
        for col, (title, key) in zip(st.columns(4), group):
            v = data[key]
            value = "—" if v is None else f"{v:,.2f}" if isinstance(v, float) else str(v)
            col.metric(title, value + (" %" if key == "use" and v is not None else ""))
    st.caption("Avant = sans nouvel achat. Après = plan retenu, mêmes ventes prévues et réceptions existantes.")
    comparison = pd.DataFrame({"Sans achat": data["before"], "Avec plan": data["after"]}).rename(index={
        "sales": "Demande satisfaite", "lost": "Demande non satisfaite", "priority": "Service pondéré (%)",
        "margin": "Marge commerciale", "revenue": "Chiffre d’affaires", "empty": "Produits épuisés",
        "below": "Sous la sécurité en fin de période"})
    st.dataframe(comparison.round(2), width="stretch")
    frame = pd.DataFrame(data["rows"]).drop(columns="pid").rename(columns=LABELS)
    if (frame["Fiabilité"] != "Sous le seuil").any():
        st.warning("Prévisions fragiles ou non évaluées. Vérifier les WAPE et les livraisons avant décision.")
    if not data["selected"]:
        st.info("Aucun achat retenu. Vérifier le budget, les minima, les dates et les ventes récupérables.")
    if data["spent"]:
        st.plotly_chart(px.pie(frame[frame["Coût"] > 0], names="Produit", values="Coût",
                               hole=.48, title="Répartition des achats"), width="stretch")
    for keys, title in [(["Besoin F5", "Retenu"], "Quantités proposées et financées"),
                        (["Non satisfait avant", "Non satisfait après"], "Demande potentiellement perdue")]:
        fig = px.bar(frame, x="Produit", y=keys, barmode="group", title=title,
                     labels={"value": "Unités", "variable": "Scénario"}, color_discrete_sequence=["#D97706", "#0F766E"])
        fig.update_xaxes(type="category")
        st.plotly_chart(fig, width="stretch")
    st.caption("Les dates F5 sont indicatives, même si la quantité retenue est nulle. Les contraintes affichées "
               "ne démontrent pas une cause unique de rejet.")
    st.dataframe(frame, hide_index=True, width="stretch")
    export = frame.map(lambda x: "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x)
    st.download_button("Exporter le détail CSV", export.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       file_name="stockguard_F6.csv", mime="text/csv")


def main():
    st.set_page_config(page_title="Optimisation budgétaire — StockGuard AI", layout="wide")
    st.title("Optimisation budgétaire (F6)")
    st.warning("Démo UCI · WAPE global du test F2 à 30 jours de 85,01 %. Stocks, coûts, délais et priorités "
               "simulés. Montants en unités monétaires simulées. Les résultats dépendent des hypothèses.")
    sf = factory()
    with session_scope(sf) as s:
        sid = s.scalar(select(Store.id).where(Store.code == DEMO_STORE_CODE))
        if sid is None:
            st.info("Charger la démo F1.")
            return
        archives = history(s, sid)
    choices = {"Nouveau plan": None} | {f"{dt} · {k} · {rid}": rid for rid, k, dt in archives}
    rid = choices[st.selectbox("Historique", list(choices))]
    if rid:
        with session_scope(sf) as s:
            data = load_plan(s, sid, rid)
        st.write(data["options"])
        display(data)
        return
    a, b, c = st.columns(3)
    budget = cents(a.number_input("Budget disponible", 0.0, 999999999.0, 3500.0, step=100.0))
    horizon = b.selectbox("Horizon (jours)", [7, 14, 30], index=2)
    strategy = c.selectbox("Stratégie", list(STRATEGIES), 3, format_func=lambda k: k+" · "+STRATEGIES[k])
    default = Options()
    weights, priorities, reserve = default.weights, default.priorities, 0
    if strategy == "D":
        weights = tuple(col.number_input(name, 0, 100, val) for col, name, val in zip(
            st.columns(3), ("Marge (%)", "Service (%)", "Priorités (%)"), weights))
    if strategy in ("C", "D"):
        with st.expander("Coefficients de priorité et sécurité"):
            priorities = tuple(col.number_input(f"Niveau {n}", 1, 100, n) for n, col in enumerate(st.columns(5), 1))
            reserve = st.slider("Valeur d’une unité de réserve finale en % d’une vente pondérée", 0, 100, 0)
    options = Options(strategy, weights, priorities, reserve)
    timeout = st.number_input("Limite de résolution (secondes)", 1, 300, 30)
    with session_scope(sf) as s:
        items, gaps = prepare(s, sid, horizon)
    if not items:
        st.info("Aucune série exploitable. Générer les prévisions F2H ou augmenter l’horizon.")
        st.write(gaps)
        return
    limits, blocked = eligibility(items)
    st.caption(f"F5 brut {sum(i.need*i.cost for i in items)/100:,.2f} · "
               f"Éligible {sum(limits[i.pid]*i.cost for i in items)/100:,.2f} · "
               f"{len(blocked)} produits bloqués par les minima fournisseurs · {len(gaps)} exclus")
    key = (sid, items, gaps, budget, options, timeout)
    if st.button("Optimiser avec HiGHS", type="primary"):
        with st.spinner("Résolution et vérification du plan…"):
            st.session_state["f6"] = (key, optimize(items, budget, options, timeout))
    old, solution = st.session_state.get("f6", (None, None))
    if old != key:
        return
    if solution.plan is None:
        st.error(f"{solution.status} · {solution.note} · {solution.seconds:.3f} s")
        return
    display(report(items, budget, options, solution, gaps))
    if st.button("Enregistrer le plan sans passer commande"):
        with session_scope(sf) as s:
            run = save_plan(s, sid, items, gaps, budget, options, solution, timeout)
        st.success(f"Plan {run} enregistré. Historique disponible au prochain affichage.")


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        st.warning(str(exc))
    except SQLAlchemyError:
        st.error("Accès MySQL impossible. Vérifier la connexion et les données du magasin.")
