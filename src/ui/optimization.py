import pandas as pd
import plotly.express as px
import streamlit as st

from src.optimization.metrics import report
from src.optimization.model import eligibility
from src.optimization.objectives import Options
from src.optimization.preparation import cents
import src.optimization.preparation as inputs
from src.optimization.service import history, load_plan, save_plan
from src.optimization.solver import optimize
from .charts import chart
from .components import csv, fmt, horizon, link, note, section, table
from .language import en, label, level, t
from .state import pref

STRATEGIES = dict(A="Maximiser la marge",B="Limiter les pertes",
                  C="Prioriser les essentiels",D="Équilibrer les objectifs")


def controls(advanced=False):
    a,b,c = st.columns([1,1,2])
    prefix = "plan_" if advanced else "sim_"
    with a:
        h = horizon(key=prefix+"h")
    amount = b.number_input("Budget",0.,999999999.,3500.,step=100.,key=prefix+"amount")
    names = {k:k+" · "+t(v) for k,v in STRATEGIES.items()}
    strategy = c.selectbox(t("Stratégie"), list(STRATEGIES),3,
                           format_func=names.__getitem__,key=prefix+"strategy")
    priorities, reserve = Options().priorities, 0
    weights = pref("weights",(40,35,25))
    if strategy == "D":
        weights = tuple(col.number_input(t(name),0,100,v,key=prefix+name) for col,name,v in zip(st.columns(3),
            ["Marge (%)","Service (%)","Priorité (%)"],weights))
    if advanced and strategy in ("C","D"):
        with st.expander(t("Priorités et réserve")):
            priorities = tuple(col.number_input(t("Niveau ")+str(n),1,100,n)
                               for n,col in enumerate(st.columns(5),1))
            reserve = st.slider(t("Valeur de la réserve (% d’une vente pondérée)"),0,100,0)
    return h, cents(amount), Options(strategy,weights,priorities,reserve)


def render(s, shop, sf):
    sid = shop.id
    archives = history(s,sid)
    choices = {t("Nouveau plan"):None} | {f"{dt} · {k} · {rid}":rid for rid,k,dt in archives}
    rid = choices[st.selectbox(t("Historique"), list(choices))]
    if rid:
        data = load_plan(s,sid,rid)
        st.json(data["options"],expanded=False)
        display(data)
        return
    with st.container(key="sgFilters"):
        section("Contraintes d’achat")
        h,budget,options = controls(True)
        timeout = st.number_input(t("Limite de résolution (s)"),1,300,30)
    items,gaps = inputs.prepare(s,sid,h)
    if not items:
        note(t("Générez les prévisions ou augmentez l’horizon."))
        link(2)
        return
    limits,blocked = eligibility(items)
    note(t("Besoin F5 ")+fmt(sum(i.need*i.cost for i in items)/100,2)+"   ·   "+
         t("Éligible ")+fmt(sum(limits[i.pid]*i.cost for i in items)/100,2)+"   ·   "+
         str(len(blocked))+t(" bloqués par minimum fournisseur")+"   ·   "+
         str(len(gaps))+t(" exclus"))
    key = (sid,items,gaps,budget,options,timeout)
    if st.button(t("Optimiser le budget"),type="primary",icon=":material/auto_graph:"):
        with st.spinner(t("Résolution et contrôle…"),show_time=True):
            st.session_state.f6 = key,optimize(items,budget,options,timeout)
    old,solution = st.session_state.get("f6",(None,None))
    if old != key:
        return
    if solution.plan is None:
        st.error(level(solution.status) if en() else solution.note)
        return
    display(report(items,budget,options,solution,gaps))
    if st.button(t("Enregistrer sans passer commande")):
        s.rollback()
        run = save_plan(s,sid,items,gaps,budget,options,solution,timeout)
        s.commit()
        st.session_state.pop("snapshot",None)
        st.success(t("Plan enregistré · ")+run)


def display(data):
    st.success(t("Plan réalisable")+f" · HiGHS · {level(data['status'])} · {data['seconds']:.3f} s · {data['origin']}")
    if data["status"] != "Optimal":
        st.warning(t("Optimalité non certifiée."))
    if data["excluded"]:
        st.warning(t("Références exclues")+" · "+", ".join(data["excluded"]))
    for group in [["initial","spent","remaining","use"],["selected","need","units","missing"]]:
        for col,k in zip(st.columns(4),group):
            v = data[k]
            col.metric({"units":t("Unités"),"initial":"Budget"}.get(k,label(k)),fmt(v,2 if k in ("initial","spent","remaining","use") else 0)+(" %" if k=="use" and v is not None else ""))
    section("Effet du plan")
    comparison = pd.DataFrame({t("Sans achat"):data["before"],t("Avec plan"):data["after"]})
    comparison.index = [t("Service pondéré (%)") if k=="priority" else label(k) for k in comparison.index]
    st.dataframe(comparison.round(2))
    frame = pd.DataFrame(data["rows"]).drop(columns="pid")
    if (frame.reliability != "Sous le seuil").any():
        st.warning(t("Prévisions fragiles ou non évaluées."))
    if en():
        def reason(r):
            if "panier" in r.reason:
                return "Supplier minimum cannot be reached."
            if r.need and not r.upper:
                return "Check limits, pack and capacity."
            return f"{r.missing} units unfunded under joint constraints." if r.missing else ("Fully funded" if r.need else "No F5 order")
        frame["reason"] = frame.apply(reason,axis=1)
    if data["spent"]:
        section("Répartition des achats")
        chart(px.pie(frame[frame.cost>0],names="sku",values="cost",hole=.58))
    else:
        st.info(t("Aucun achat retenu."))
    for keys,title in [(["need","qty"],"Besoin et financement"),
                       (["before_lost","lost"],"Pertes avant et après")]:
        section(title)
        chart(px.bar(frame.rename(columns={k:label(k) for k in keys}),x="sku",
                     y=[label(k) for k in keys],barmode="group").update_xaxes(type="category"))
    st.caption(t("Dates F5 indicatives. Marge commerciale estimée hors frais."))
    table(frame)
    csv(frame,"F6")
    link(8)
    link(7)
