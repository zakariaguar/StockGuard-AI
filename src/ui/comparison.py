from time import perf_counter

import pandas as pd
import plotly.express as px
import streamlit as st

from src.evaluation.backtesting import history_state, observations, windows
from src.evaluation.comparison import POLICIES, compare, prepare_policies, summary
from src.forecasting.service import DEMO_UCI_CLOSED_WEEKDAYS
from src.simulation.snapshot import capture
from .charts import chart
from .components import csv, fmt, note, section, table
from .explanation import controls, serialize
from .language import en, label, t
from .state import sales


def render(s,shop,sf):
    sid = shop.id
    with st.container(key="sgFilters"):
        h,budget,options = controls()
        mode = st.radio(t("Évaluation"),[t("Projection"),"Backtesting"],horizontal=True)
        names = {"P1":t("Manuelle"),"P2":t("Classique"),"P3":"StockGuard AI",
                 "H":t("Contrôle heuristique")}
        policies = st.multiselect(t("Politiques"),POLICIES,default=POLICIES,
                                   format_func=lambda k:k+" · "+names[k])
        df,_ = sales(s,sid)
        if df.empty:
            st.info(t("Importez vos ventes."))
            return
        closed = tuple(DEMO_UCI_CLOSED_WEEKDAYS) if shop.is_demo else ()
        end,count,shock = max(df.sale_date),1,0
        if mode == "Backtesting":
            st.warning(t("Réentraînement de plusieurs minutes. Stocks et prix fictifs. Aucune supériorité générale démontrée."))
            a,b = st.columns(2)
            end = a.date_input(t("Fin au plus tard"),end,min_value=min(df.sale_date),max_value=end)
            count = b.selectbox(t("Fenêtres"),[1,2,3])
        else:
            shock = st.selectbox(t("Choc imprévu de demande (%)"),[0,30])
            note(t("Demande commune issue de F2. Cette hypothèse peut favoriser P3 et H. Marge simulée hors frais."))
        key = (sid,h,mode == "Backtesting",tuple(policies),budget,options,end,count,shock)
        if st.button(t("Comparer"),type="primary",icon=":material/compare_arrows:"):
            st.session_state.pop("f9",None)
            if not policies:
                st.warning(t("Sélectionnez une méthode."))
                return
            start = perf_counter()
            results = {}
            with st.spinner(t("Rejeu des politiques…"),show_time=True):
                origins = windows(df,h,end,count,closed) if mode == "Backtesting" else [None]
                for origin in origins:
                    state,past = history_state(df,sid,origin,h,closed) if origin else (capture(s,sid,h),df)
                    prepared = prepare_policies(state,past,closed,policies)
                    actual = observations(df,state,closed) if origin else None
                    results[str(state.products[0].item.origin)] = compare(state,prepared,budget,options,actual,shock)
            st.session_state.f9 = key,results,perf_counter()-start
    old,results,elapsed = st.session_state.get("f9",(None,None,0))
    if old != key:
        return
    st.caption(f"{mode} · {elapsed:.2f} s · "+t("Ventes observées comme approximation de la demande."))
    totals = pd.DataFrame([dict(origin=d,**row) for d,reports in results.items() for row in summary(reports)])
    detail = pd.DataFrame([dict(origin=d,policy=p,**row) for d,reports in results.items() for p,r in reports.items() for row in r["rows"]])
    for d,reports in results.items():
        section(t("Décision du ")+d)
        for col,(p,r) in zip(st.columns(len(reports)),reports.items()):
            m = r["metrics"]
            col.metric(p+" · "+label("service"),fmt(m["service"],2))
            col.caption(label("spent")+" "+fmt(m["spent"],2)+" · "+label("margin")+" "+fmt(m["margin"],2))
            if not r["feasible"]:
                col.error(t("Plan irréalisable"))
        if r["excluded"]:
            st.warning(t("Exclusions · ")+", ".join(r["excluded"]))
        if {"H","P3"} <= reports.keys():
            a,b = reports["P3"],reports["H"]
            same = all(x["qty"]==y["qty"] for x,y in zip(a["rows"],b["rows"]))
            st.write(t("Quantités identiques") if same else t("Quantités différentes"),
                     f" · P3 − H · {label('margin')} {a['metrics']['margin']-b['metrics']['margin']:+.2f} · "
                     f"{label('sales')} {a['metrics']['sales']-b['metrics']['sales']:+.2f}")
    for col,k in zip(st.columns(2),["lost","margin"]):
        with col.container(border=True):
            section(label(k))
            chart(px.bar(totals,x="origin",y=k,color="policy",barmode="group",
                         labels={"origin":"Date",k:label(k),"policy":label("policy")}).update_xaxes(type="category"))
    section("Meilleures valeurs par indicateur")
    metrics = ["service","priority","margin","revenue","lost","short_days","shortage","excess","capital","below","outage_days","empty"]
    scores = totals[totals.feasible][["origin","policy",*metrics]].copy()
    scores[metrics] = scores[metrics].apply(pd.to_numeric)

    def highlights(frame):
        styles = pd.DataFrame("",index=frame.index,columns=frame.columns)
        for k in metrics:
            best = frame.groupby("origin")[k].transform("max" if k in metrics[:4] else "min")
            styles.loc[frame[k]==best,k] = "background-color: #cff5e8; color: #07594f; font-weight: bold"
        return styles
    st.dataframe(scores.style.apply(highlights,axis=None).format(precision=2,na_rep="—"),hide_index=True,
                 column_config={k:label(k) if k!="priority" else t("Service pondéré") for k in scores})
    st.caption(t("Les ex æquo sont inclus. Aucun classement global. Comparez aussi dépenses et stocks finaux."))
    table(totals.rename(columns={"priority":t("Service pondéré")}))
    with st.expander(t("Détail par produit")):
        table(detail)
    csv(totals,"F9")
    csv(detail,"SKU")
    st.download_button(t("Dossier JSON"),serialize(results),"F9.json","application/json")
