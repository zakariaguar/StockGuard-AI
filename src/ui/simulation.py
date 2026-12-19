import pandas as pd
import plotly.express as px
import streamlit as st

from src.simulation.engine import run
from src.simulation.scenario import EXPERIMENTS, Scenario
from src.simulation.sensitivity import LEVELS, sweep
from src.simulation.service import history, load, save
import src.simulation.snapshot as inputs
from .charts import chart
from .components import csv, fmt, note, section, table
from .language import en, label, level, t
from .optimization import controls

PRESETS = ["Neutre","Forte demande","Baisse de demande",
           "Retard fournisseur","Budget réduit","Inflation","Crise combinée"]
FACTORS = dict(demand=("Demande (%)","lost"),budget=("Budget (%)","service"),
               delay=("Retard (j)","empty"),cost=("Coût (%)","margin"))


def reset():
    for k in list(st.session_state):
        if k.startswith("sim_"):
            del st.session_state[k]


def render(s,shop,sf):
    sid = shop.id
    note(t("Simulation déterministe. Aucun changement des stocks, ventes ou commandes."))
    archives = history(s,sid)
    choices = {t("Nouvelle simulation"):None} | {f"{dt} · {name} · #{k}":k for k,name,dt in archives}
    a,b = st.columns([3,1],vertical_alignment="bottom")
    rid = choices[a.selectbox(t("Historique"),list(choices),key="sim_history")]
    b.button(t("Réinitialiser"),on_click=reset,icon=":material/refresh:")
    if rid is not None:
        _,saved = load(s,sid,rid)
        st.json({"scenario":saved["scenario"],"options":saved["options"]},expanded=False)
        display(saved)
        return
    with st.container(key="sgFilters"):
        h,budget,options = controls()
    state = inputs.capture(s,sid,h)
    section("Choisir un scénario")
    icons = "remove trending_up trending_down schedule savings price_change warning_amber".split()
    presets = [f":material/{icon}: {t(name)}" for icon, name in zip(icons, PRESETS)]
    n = st.pills(t("Scénario"),range(7),format_func=presets.__getitem__,
                 default=1,key="sim_preset",label_visibility="collapsed") or 0
    settings = EXPERIMENTS[f"E{n}"]
    demand,delay,delta,cost = [col.number_input(t(name),lo,hi,v,key=f"sim_{n}_{j}")
        for j,(col,name,lo,hi,v) in enumerate(zip(st.columns(4),[FACTORS[k][0] for k in ["demand","delay","budget","cost"]],
            [-100,0,-100,-99],[500,365,500,500],[settings.demand,settings.delay,settings.budget,settings.cost]))]
    with st.expander(t("Livraisons, périmètre et sensibilité")):
        a,b = st.columns(2)
        existing = a.checkbox(t("Décaler les commandes en cours"),True,key="sim_existing")
        future = b.checkbox(t("Allonger les nouveaux délais"),True,key="sim_future")
        first,last = st.slider(t("Variation de la demande (jours)"),1,h,(1,h),key=f"sim_window{h}")
        categories = sorted({r.category for r in state.products if r.category})
        modes = ["Tous","Produits"]+(["Catégorie"] if categories else [])+(["Fournisseur"] if state.suppliers else [])
        scopes = {k:t(k) for k in modes}
        mode = st.selectbox(t("Périmètre hors budget"),modes,format_func=scopes.__getitem__,key="sim_scope")
        skus,category,supplier = (),None,None
        if mode.startswith("Produits"):
            skus = tuple(st.multiselect(t(mode),[r.item.sku for r in state.products],key="sim_sku"))
            if not skus:
                st.info(t("Sélectionnez un produit."))
                return
        elif mode.startswith("Cat"):
            category = st.selectbox(t(mode),categories,key="sim_category")
        elif mode.startswith("Fourn"):
            supplier = st.selectbox(t(mode),state.suppliers,key="sim_supplier")
        timeout = st.number_input(t("Limite par résolution (s)"),1,120,30,key="sim_timeout")
        labels = {k:t(FACTORS[k][0]) for k in LEVELS}
        factors = st.multiselect(t("Sensibilité · un facteur à la fois"),
                                 list(LEVELS),format_func=labels.__getitem__,key="sim_factors")
    sc = Scenario(demand,delay,delta,cost,existing,future,first,last,skus,category,supplier)
    key = (state,sc,budget,options,timeout,tuple(factors))
    if st.button(t("Lancer la simulation"),type="primary",icon=":material/play_arrow:"):
        st.session_state.pop("sim_result",None)
        with st.spinner(t("Recalcul des scénarios…"),show_time=True):
            result = run(state,sc,budget,options,timeout)
            result["sensitivity"] = {f:sweep(state,f,budget,options,timeout,scope=sc) for f in factors}
            st.session_state.sim_result = key,result
    old,result = st.session_state.get("sim_result",(None,None))
    if old == key:
        display(result)
        name = st.text_input(t("Nom de la simulation"),t(PRESETS[n]),max_chars=150,key=f"sim_name{n}")
        if st.button(t("Enregistrer la simulation")):
            s.rollback()
            number = save(s,sid,name,state,result)
            s.commit()
            st.success(t("Simulation enregistrée")+f" · #{number}")


def display(result):
    st.caption(f"{result['origin']} · {result['horizon']} d · {result['seconds']:.2f} s · "+
               t("B − A mesure le choc, C − B l’adaptation."))
    if result["excluded"]:
        st.warning(t("Hors calcul · ")+", ".join(result["excluded"]))
    for col,k,title in zip(st.columns(3),"ABC",["Plan initial","Plan inchangé","Adaptation"]):
        case = result[k]
        with col:
            section(k+" · "+t(title))
            if case["feasible"]:
                st.success(level(case["status"]))
            else:
                st.error(t("Plan irréalisable"))
            for metric in ["service","spent","margin"]:
                st.metric(label(metric),fmt(case["metrics"][metric],2))
            st.caption(f"HiGHS · {case['solver']:.3f} s")
            if not case["feasible"]:
                if en():
                    st.caption("Check budget, supplier minimums and storage limits.")
                else:
                    st.caption(" ".join(case["violations"]))
    section("Points à vérifier")
    if en():
        a,b,c = [result[k]["metrics"] for k in "ABC"]
        if not result["B"]["feasible"]:
            st.warning("Do not apply B. Budget overrun: "+fmt(max(0,-b["remaining"]),2))
        st.write(f"Adaptation vs B · units served {c['sales']-b['sales']:+.2f} · estimated margin {c['margin']-b['margin']:+.2f}")
        for k in ["lost","excess"]:
            r = max(result["C"]["rows"],key=lambda x:x[k])
            if r[k]:
                st.write(f"Review {r['sku']} · {label(k)} under C {r[k]:.2f}")
    else:
        for text in result["advice"]:
            st.write("• "+text)
    metrics = pd.DataFrame({k:result[k]["metrics"] for k in "ABC"})
    gap = st.selectbox(t("Écart"),["B-A","C-B","C-A"])
    delta = pd.DataFrame(result["gaps"][gap]).T.rename(columns=dict(delta="Δ",relative="Δ (%)",points="pp"))
    names = {k:label(k) for k in metrics.index}
    names["priority"] = t("Service pondéré (%)")
    st.dataframe(metrics.join(delta).rename(index=names).round(3))
    for col,keys,title in zip(st.columns(2),[["sales","lost"],["budget","spent","margin"]],
                              ["Volumes","Montants simulés"]):
        with col.container(border=True):
            section(title)
            chart(px.bar(metrics.loc[keys].rename(index=names).T,barmode="group"))
    frame = pd.concat([pd.DataFrame(result[k]["rows"]).assign(situation=k,applicable=result[k]["feasible"]) for k in "ABC"])
    selected = st.multiselect(t("Références"),frame.sku.unique().tolist(),placeholder=t("Tous"))
    detail = frame[frame.sku.isin(selected)] if selected else frame
    table(detail)
    csv(detail,"F7")
    for factor,points in result.get("sensitivity",{}).items():
        x,y = FACTORS[factor]
        section(t("Sensibilité · ")+t(x))
        df = pd.DataFrame(points)
        chart(px.line(df,x="level",y=y,markers=True,labels={"level":t(x),y:label(y)}))
        table(df[["level","budget","service","lost","empty","margin","status"]])
