from pathlib import Path
import sys

import streamlit as st
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.database import Product, create_mysql_engine, create_session_factory
from src.evaluation.ui import controls, serialize
import pandas as pd
import plotly.express as px
from time import perf_counter

from src.evaluation.backtesting import history_state, observations, windows
from src.evaluation.comparison import POLICIES, compare, prepare_policies, summary
from src.forecasting.service import load_store_sales_dataframe, DEMO_UCI_CLOSED_WEEKDAYS
from src.simulation.snapshot import capture


def render(s):
    st.title("Comparer les stratégies")
    store, h, budget, options = controls(s)
    mode = st.radio("Évaluation", ["Projection", "Backtesting"], horizontal=True)
    st.caption("P1 règles fixes · P2 moyenne mobile · P3 StockGuard AI · H mêmes besoins F5, allocation heuristique")
    policies = st.multiselect("Politiques", POLICIES, default=POLICIES)
    df, _ = load_store_sales_dataframe(s, store.id)
    if df.empty:
        raise ValueError("Importer des ventes pour ce magasin.")
    closed = tuple(DEMO_UCI_CLOSED_WEEKDAYS) if store.is_demo else ()
    end, count, shock = max(df.sale_date), 1, 0
    if mode == "Backtesting":
        st.info("Fenêtres disjointes complètes. Stocks et prix fictifs. Le réentraînement peut prendre plusieurs minutes.")
        end = st.date_input("Fin au plus tard", end, min_value=min(df.sale_date), max_value=end)
        count = st.selectbox("Fenêtres", [1, 2, 3])
    else:
        st.info("Demande commune issue de F2. Cette référence peut favoriser P3. Gains hypothétiques.")
        shock = st.selectbox("Choc imprévu de demande (%)", [0, 30])
    key = (store.id, h, mode, tuple(policies), budget, options, end, count, shock)
    if st.button("Comparer", type="primary"):
        st.session_state.pop("f9", None)
        if not policies:
            raise ValueError("Sélectionner une politique.")
        start = perf_counter()
        results = {}
        with st.spinner("Calcul des décisions et rejeu commun…"):
            origins = windows(df, h, end, count, closed) if mode == "Backtesting" else [None]
            for origin in origins:
                if origin:
                    state, past = history_state(df, store.id, origin, h, closed)
                else:
                    state, past = capture(s, store.id, h), df
                prepared = prepare_policies(state, past, closed, policies)
                actual = observations(df, state, closed) if origin else None
                label = str(state.products[0].item.origin)
                results[label] = compare(state, prepared, budget, options, actual, shock)
        st.session_state.f9 = (key, results, perf_counter()-start)
    old, results, elapsed = st.session_state.get("f9", (None, None, 0))
    if old != key:
        return
    st.caption("Historique des ventes commun. Pour les produits récents, F2 peut se limiter "
               "à une moyenne sans évaluation. Les dates de fermeture dépendent du magasin.")
    st.caption(f"Durée totale {elapsed:.2f} s · montants simulés · marge commerciale hors frais")
    table = pd.DataFrame([dict(origin=d, **row) for d, reports in results.items() for row in summary(reports)])
    detail = pd.DataFrame([dict(origin=d, policy=p, **row) for d, reports in results.items()
                           for p, report in reports.items() for row in report["rows"]])
    for d, reports in results.items():
        st.subheader(f"Décision en fin de journée du {d}")
        for col, (p, r) in zip(st.columns(len(reports)), reports.items()):
            m = r["metrics"]
            col.metric(p+" · service", f"{m['service']:.2f} %" if m["service"] is not None else "—")
            col.caption(f"Dépensé {m['spent']:.2f} · marge {m['margin']:.2f}")
            if not r["feasible"]:
                col.error(" ".join(r["violations"]))
        if r["excluded"]:
            st.warning(f"Exclusions communes {r['excluded']}")
        if {"H", "P3"} <= reports.keys():
            a, b = (reports[k] for k in ("P3", "H"))
            same = all(x["qty"] == y["qty"] for x, y in zip(a["rows"], b["rows"]))
            st.write(("Mêmes quantités." if same else "Quantités différentes.") +
                     f" P3 moins H · marge {a['metrics']['margin']-b['metrics']['margin']:+.2f} · "
                     f"ventes {a['metrics']['sales']-b['metrics']['sales']:+.2f} u.")
    st.dataframe(table, hide_index=True)
    st.caption("shortage = références avec pertes · short_days = jours-produit avec pertes · "
               "outage_days = jours distincts · priority = service pondéré (%) · capital = valeur excédentaire.")
    for metric, title in (("lost", "Demande non servie"), ("margin", "Marge commerciale")):
        st.plotly_chart(px.bar(table, x="origin", y=metric, color="policy", barmode="group", title=title))
    st.write("Comparer les pertes à la dépense et au stock final. Un optimum du modèle ne garantit ni la meilleure marge ni le meilleur service observé.")
    st.dataframe(detail, hide_index=True)
    # Les références importées sont des chaînes libres dans un tableur.
    detail["sku"] = detail.sku.map(lambda x: "'"+x if x.lstrip().startswith(("=", "+", "-", "@")) else x)
    for name, data in (("synthese", table), ("produits", detail)):
        st.download_button("CSV "+name, data.to_csv(index=False).encode("utf-8-sig"), name+".csv", "text/csv")
    st.download_button("Dossier JSON", serialize(results), "comparaison.json", "application/json")


try:
    with create_session_factory(create_mysql_engine())() as session:
        render(session)
except ValueError as exc:
    st.warning(str(exc))
except SQLAlchemyError:
    st.error("Accès au magasin impossible. Vérifier la connexion.")
