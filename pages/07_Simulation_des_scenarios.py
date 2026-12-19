"""F7 — scénarios privés du magasin courant."""
from pathlib import Path
import sys

import pandas as pd
import plotly.express as px
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.database import DEMO_STORE_CODE, Store, create_mysql_engine, create_session_factory, session_scope
from src.optimization.objectives import Options
from src.optimization.preparation import cents
from src.simulation.engine import run
from src.simulation.scenario import EXPERIMENTS, Scenario
from src.simulation.sensitivity import LEVELS, sweep
from src.simulation.service import history, load, save
from src.simulation.snapshot import capture

PRESETS = ["Neutre", "Forte demande", "Baisse de la demande", "Retard fournisseur",
           "Restriction budgétaire", "Inflation des coûts", "Crise combinée"]
LABELS = dict(demand="Demande", sales="Servie", lost="Non satisfaite", service="Service (%)",
              priority="Service pondéré (%)", empty="Épuisements", below="Sous sécurité à la fin",
              low="Sous sécurité au moins une fois", surplus="Produits en surstock final",
              initial="Disponible initial", final="Disponible final", excess="Excédent final",
              capital="Capital excédentaire final", current_excess="Excédent actuel",
              current_capital="Capital excédentaire actuel", selected="Produits commandés virtuellement",
              recommended="Besoin F5 connu", unknown="Besoins indéterminés", required="Coût F5 connu",
              qty="Quantité du plan", budget="Budget", spent="Coût des achats", remaining="Solde",
              use="Utilisation (%)", incoming="Réceptions engagées", late="Livraisons proposées hors horizon",
              revenue="Chiffre d’affaires", margin="Marge estimée")
FACTORS = {"demand": ("Demande (%)", "lost"), "budget": ("Budget (%)", "service"),
           "delay": ("Retard (jours)", "empty"), "cost": ("Coût (%)", "margin")}


@st.cache_resource
def factory():
    return create_session_factory(create_mysql_engine())


def reset():
    for key in list(st.session_state):
        if key.startswith("sim_"):
            del st.session_state[key]


def display(result):
    st.caption(f"Référence {result['origin']} · {result['horizon']} jours · {result['seconds']:.3f} s hors lecture SQL. "
               "B − A mesure le choc, C − B l’adaptation. Un solde plus élevé ne constitue pas un bénéfice.")
    st.caption("Le temps total A/B/C inclut la transformation commune et exclut l’analyse de sensibilité. "
               "Les besoins F5 sont indicatifs. B conserve les décisions initiales même si le besoin change.")
    if result["excluded"]:
        st.warning("Hors périmètre : " + str(result["excluded"]))
    labels = {"A": "A · Référence", "B": "B · Plan inchangé", "C": "C · Adaptation"}
    for col, (key, label) in zip(st.columns(3), labels.items()):
        case = result[key]
        with col:
            st.subheader(label)
            if case["feasible"]:
                st.success(case["status"])
            else:
                st.error("Non applicable · " + " ".join(case["violations"]))
            st.caption(f"Calcul {case['seconds']:.3f} s · solveur {case['solver']:.3f} s")
            for k in ("service", "spent", "margin"):
                v = case["metrics"][k]
                st.metric(LABELS[k], "—" if v is None else f"{v:,.2f}")
            st.caption(case["note"])
    if not result["B"]["feasible"]:
        st.warning("B reste un contrefactuel irréalisable dans les tableaux, graphiques et écarts.")
    st.subheader("Points à vérifier")
    for text in result["advice"]:
        st.write("• " + text)
    table = pd.DataFrame({k: result[k]["metrics"] for k in labels}).reindex(LABELS)
    gap = st.selectbox("Écart à examiner", ["B-A", "C-B", "C-A"])
    change = pd.DataFrame(result["gaps"][gap]).T.rename(
        columns=dict(delta="Écart", relative="Variation (%)", points="Points de %"))
    st.dataframe(table.join(change).rename(index=LABELS).round(3), width="stretch")
    for keys, title in [(["sales", "lost"], "Demande par situation"), (["budget", "spent", "margin"], "Montants simulés")]:
        st.plotly_chart(px.bar(table.loc[keys].rename(index=LABELS).T, barmode="group",
                               labels={"index": "Situation", "value": title, "variable": "Indicateur"},
                               title=title), width="stretch")
    frame = pd.concat([pd.DataFrame(result[k]["rows"]).assign(
        situation=k, applicable=result[k]["feasible"]) for k in labels], ignore_index=True)
    names = dict(LABELS, sku="SKU", forecast="Prévision", reliability="Fiabilité", wape="WAPE (%)",
                 order="Commande", arrival="Réception", date="Épuisement", purchase="Coût futur",
                 lead="Délai", priority="Priorité", risk="Risque", safety="Sécurité",
                 situation="Situation", applicable="Plan applicable")
    st.subheader("Détail par produit")
    selected = st.multiselect("Afficher certaines références", frame.sku.unique().tolist())
    detail = (frame[frame.sku.isin(selected)] if selected else frame).rename(columns=names)
    st.dataframe(detail, width="stretch", hide_index=True)
    export = detail.map(lambda x: "'" + x if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@")) else x)
    st.download_button("Exporter les trois situations en CSV", export.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       file_name="stockguard_F7.csv", mime="text/csv")
    for factor, points in result.get("sensitivity", {}).items():
        st.caption(f"Sensibilité déterministe · {sum(p['seconds'] for p in points):.3f} s dont "
                   f"{sum(p['solver'] for p in points):.3f} s de solveur.")
        x, y = FACTORS[factor]
        df = pd.DataFrame(points)
        st.plotly_chart(px.line(df, x="level", y=y, markers=True, labels={"level": x, y: LABELS[y]}),
                        width="stretch")
        st.dataframe(df[["level", "budget", "service", "lost", "empty", "margin", "status"]].rename(
            columns=dict(LABELS, level=x, status="Solveur")), hide_index=True)


def main():
    st.set_page_config(page_title="Simulations — StockGuard AI", layout="wide")
    st.title("Simulation de scénarios (F7)")
    st.warning("Hypothèses déterministes, sans intervalle de confiance. WAPE global F2 de 85,01 % à 30 jours. "
               "Ventes UCI observées, stocks, délais, coûts, capacités et priorités simulés. "
               "Montants simulés, aucune commande réelle.")
    sf = factory()
    with session_scope(sf) as s:
        sid = s.scalar(select(Store.id).where(Store.code == DEMO_STORE_CODE))
        if sid is None:
            st.info("Charger la démo F1.")
            return
        archives = history(s, sid)
    st.button("Réinitialiser les paramètres", on_click=reset)
    choices = {"Nouvelle simulation": None} | {f"{dt} · {name} · #{key}": key for key, name, dt in archives}
    rid = choices[st.selectbox("Historique", list(choices), key="sim_history")]
    if rid is not None:
        with session_scope(sf) as s:
            _, saved = load(s, sid, rid)
        st.write(saved["scenario"], saved["options"])
        display(saved)
        return
    a, b, c = st.columns(3)
    horizon = a.selectbox("Horizon (jours)", [7, 14, 30], 2, key="sim_h")
    amount = b.number_input("Budget initial", 0.0, 999999999.0, 3500.0, key="sim_amount")
    strategy = c.selectbox("Stratégie F6", ["A · Marge", "B · Volume", "C · Priorités", "D · Équilibre"], 3,
                           key="sim_strategy")[0]
    with session_scope(sf) as s:
        state = capture(s, sid, horizon)
    weights = Options().weights
    if strategy == "D":
        weights = tuple(col.number_input(label, 0, 100, val, key=f"sim_weight{n}")
                        for n, (col, label, val) in enumerate(zip(st.columns(3),
                        ("Marge (%)", "Service (%)", "Priorités (%)"), weights)))
    options = Options(strategy, weights)
    preset = st.selectbox("Scénario prédéfini à personnaliser", PRESETS, 1, key="sim_preset")
    n = PRESETS.index(preset)
    settings = EXPERIMENTS[f"E{n}"]
    cols = st.columns(4)
    demand, delay, budget, cost = [
        col.number_input(label, lo, hi, val, key=f"sim_{n}_{j}") for j, (col, label, lo, hi, val) in
        enumerate(zip(cols, ("Demande (%)", "Retard (j)", "Budget (%)", "Coût futur (%)"),
                      (-100, 0, -100, -99), (500, 365, 500, 500),
                      (settings.demand, settings.delay, settings.budget, settings.cost)))]
    a, b = st.columns(2)
    existing = a.checkbox("Décaler les commandes en cours", True, key="sim_existing")
    future = b.checkbox("Allonger le délai des nouveaux achats", True, key="sim_future")
    first, last = st.slider("Jours de variation de la demande", 1, horizon, (1, horizon), key=f"sim_window{horizon}")
    modes = ["Tous", "Produits"]
    categories = sorted({r.category for r in state.products if r.category})
    if categories:
        modes.append("Catégorie")
    if state.suppliers:
        modes.append("Fournisseur")
    mode = st.selectbox("Périmètre hors budget global", modes, key="sim_scope")
    skus, category, supplier = (), None, None
    if mode == "Produits":
        skus = tuple(st.multiselect("Produits concernés", [r.item.sku for r in state.products], key="sim_sku"))
        if not skus:
            st.info("Sélectionner au moins un produit.")
            return
    elif mode == "Catégorie":
        category = st.selectbox("Catégorie", categories, key="sim_category")
    elif mode == "Fournisseur":
        supplier = st.selectbox("Identifiant fournisseur", state.suppliers, key="sim_supplier")
    sc = Scenario(demand, delay, budget, cost, existing, future, first, last, skus, category, supplier)
    timeout = st.number_input("Limite par optimisation (s)", 1, 120, 30, key="sim_timeout")
    factors = st.multiselect("Sensibilité · un facteur à la fois, autres variations à zéro",
                             list(LEVELS), format_func=lambda k: FACTORS[k][0], key="sim_factors")
    key = (state, sc, amount, options, timeout, tuple(factors))
    if st.button("Lancer la simulation", type="primary"):
        st.session_state.pop("sim_result", None)
        with st.spinner("Calcul des trajectoires et arbitrages HiGHS…"):
            result = run(state, sc, cents(amount), options, timeout)
            result["sensitivity"] = {f: sweep(state, f, cents(amount), options, timeout, scope=sc) for f in factors}
            st.session_state["sim_result"] = key, result
    old, result = st.session_state.get("sim_result", (None, None))
    if old == key:
        display(result)
        name = st.text_input("Nom de la simulation", preset, max_chars=150, key=f"sim_name{n}")
        if st.button("Enregistrer uniquement la simulation"):
            with session_scope(sf) as s:
                number = save(s, sid, name, state, result)
            st.success(f"Simulation #{number} enregistrée. Historique disponible au prochain affichage.")


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        st.warning(str(exc))
    except SQLAlchemyError:
        st.error("Accès à la base impossible. Vérifier la connexion et les données du magasin.")
