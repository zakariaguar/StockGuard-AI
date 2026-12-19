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
from .optimization import STRATEGIES, Options, cents
from .state import pref
from .components import horizon
from .workspace import tr, plot, line
import plotly.graph_objects as go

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
    archives = history(s,sid)
    choices = {t("Nouvelle simulation"):None} | {f"{dt} · {name} · #{k}":k for k,name,dt in archives}
    a,b,c = st.columns([3,2,1],vertical_alignment="center")
    a.caption(t("Simulation déterministe. Aucun changement des stocks, ventes ou commandes."))
    rid = choices[b.selectbox(t("Historique"),list(choices),key="sim_history",label_visibility="collapsed")]
    c.button(t("Réinitialiser"),on_click=reset,icon=":material/refresh:")
    if rid is not None:
        _,saved = load(s,sid,rid)
        st.json({"scenario":saved["scenario"],"options":saved["options"]},expanded=False)
        display(saved)
        return
    presets = [t(name) for name in PRESETS]
    n = st.pills(t("Scénario"),range(7),format_func=presets.__getitem__,
                 default=1,key="sim_preset",label_visibility="collapsed")
    if n is None:
        st.info(tr("Choisissez un scénario.","Choose a scenario."))
        return
    settings = EXPERIMENTS[f"E{n}"]
    rail,main = st.columns([1,2.3])
    with rail.container(border=True,key="panelControls"):
        section(tr("Plan de référence","Baseline plan"))
        a,b = st.columns(2)
        with a:
            h = horizon("sim_h")
        budget = cents(b.number_input("Budget",0.,999999999.,3500.,step=100.,key="sim_amount"))
        names = {k:t(v) for k,v in STRATEGIES.items()}
        strategy = st.selectbox(t("Stratégie"), list(STRATEGIES),3,
                                format_func=names.__getitem__,key="sim_strategy")
        weights = pref("weights",(40,35,25))
        if strategy == "D":
            with st.expander(tr("Pondération","Weights")):
                weights = tuple(st.number_input(t(name),0,100,v,key="sim_"+name)
                                for name,v in zip(["Marge (%)","Service (%)","Priorité (%)"],weights))
        options = Options(strategy,weights,Options().priorities,0)
        state = inputs.capture(s,sid,h)
        section(tr("Perturbations","Disruptions"))
        demand,delay,delta,cost = [col.number_input(t(FACTORS[k][0]),lo,hi,v,key=f"sim_{n}_{j}")
            for j,(col,k,lo,hi,v) in enumerate(zip(st.columns(2)+st.columns(2),["demand","delay","budget","cost"],
                [-100,0,-100,-99],[500,365,500,500],[settings.demand,settings.delay,settings.budget,settings.cost]))]
        with st.expander(t("Livraisons, périmètre et sensibilité")):
            a,b = st,st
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
    with main:
        old,result = st.session_state.get("sim_result",(None,None))
        if old == key:
            display(result)
            name = st.text_input(t("Nom de la simulation"),t(PRESETS[n]),max_chars=150,key=f"sim_name{n}")
            if st.button(t("Enregistrer la simulation")):
                s.rollback()
                number = save(s,sid,name,state,result)
                s.commit()
                st.success(t("Simulation enregistrée")+f" · #{number}")
        else:
            with st.container(border=True,key="panelReady"):
                section(tr("Base de calcul","Simulation inputs"))
                line(tr("Produits retenus","Included products"),len(state.products))
                line(tr("Stock disponible (u.)","Available stock (units)"),fmt(sum(r.item.available for r in state.products)))
                line(tr("Demande de référence (u.)","Baseline demand (units)"),
                     fmt(sum(d.demand for r in state.products for d in r.item.days),1))
                line(tr("Produits exclus","Excluded products"),len(state.excluded))
                st.divider()
                section(tr("Comparer trois décisions","Compare three decisions"))
                for letter,fr,eng in [
                    ("A","Plan initial · conditions de référence","Baseline · original conditions"),
                    ("B","Même commande après perturbation","Original order under disruption"),
                    ("C","Commande recalculée sous contraintes","Replanned order under constraints")]:
                    line(letter,tr(fr,eng))
                st.caption(tr("Lancez la simulation pour comparer le budget, le service et le stock final.",
                              "Run the simulation to compare budget, service and closing stock."))


def summary(result):
    metrics = {k:result[k]["metrics"] for k in "ABC"}
    b = metrics["B"]
    if not result["B"]["feasible"]:
        text = tr("B · Plan irréalisable", "B · Infeasible plan")
        if b["remaining"] < 0:
            text += tr("　Dépassement du budget de ","　Over budget by ")+fmt(-b["remaining"],2)
        st.html(f'<div class="signal">{text}</div>')
    with st.container(border=True,key="panelCompare"):
        head = tr(["Indicateur","A · Initial","B · Inchangé","C · Adapté","Choc B−A","Effet C−B"],
                  ["Measure","A · Baseline","B · Unchanged","C · Adapted","Shock B−A","Effect C−B"])
        rows = []
        for key,fr,eng,d in [
            ("budget","Budget","Budget",2),("spent","Dépenses","Spend",2),
            ("remaining","Solde","Balance",2),("service","Service (%)","Service (%)",2),
            ("empty","Réf. en rupture","Stockouts (SKUs)",0),
            ("lost","Non servi (u.)","Unmet (units)",1),("excess","Surstock (u.)","Excess (units)",1),
            ("margin","Marge estimée","Est. margin",2)]:
            cells = [tr(fr,eng)]+[fmt(metrics[k][key],d) for k in "ABC"]
            for gap in ("B-A","C-B"):
                v = result["gaps"][gap][key]["delta"]
                cells.append(("+" if v and v>0 else "")+fmt(v,d)+(" pt" if key=="service" and v is not None else ""))
            rows.append("<tr>"+"".join(f"<td>{v}</td>" for v in cells)+"</tr>")
        st.html('<div class="scroll"><table class="sheet comparison"><thead><tr>'+
                "".join(f"<th>{k}</th>" for k in head)+"</tr></thead><tbody>"+"".join(rows)+"</tbody></table></div>")
        st.caption(f"{result['origin']} · {result['horizon']} "+tr("jours","days")+f" · {result['seconds']:.2f} s · "+
                   tr("Montants en unités monétaires · pt = points de service","Currency units · pt = service percentage points"))
    for col,key,title in zip(st.columns(2),["spent","service"],
                             [tr("Dépenses et plafond","Spend and budget cap"),tr("Demande satisfaite","Demand served")]):
        with col.container(border=True,key="panel"+key):
            section(title)
            fig = go.Figure()
            vals = [metrics[k][key] for k in "ABC"]
            fig.add_bar(y=list("ABC"),x=vals,orientation="h",width=.47,
                        marker_color=["#486782","#b86228" if not result["B"]["feasible"] else "#7593a2","#097761"],
                        text=[fmt(v,2)+(" %" if key=="service" and v is not None else "") for v in vals],
                        textposition="inside",textfont_size=12,constraintext="none",hovertemplate="%{y} · %{text}<extra></extra>")
            if key=="spent":
                fig.add_scatter(y=list("ABC"),x=[metrics[k]["budget"] for k in "ABC"],mode="markers",
                                marker=dict(symbol="line-ns",size=20,line=dict(width=2,color="#132e36")),
                                hovertemplate="Budget · %{x:,.2f}<extra></extra>")
            else:
                fig.update_xaxes(range=[0,100],ticksuffix="%")
            fig.update_layout(uniformtext_minsize=11,uniformtext_mode="hide")
            fig.update_yaxes(autorange="reversed",showgrid=False)
            plot(fig,154)


def display(result):
    if result["excluded"]:
        st.warning(t("Hors calcul · ")+", ".join(result["excluded"]))
    summary(result)
    with st.expander(tr("Diagnostic des trois plans","Plan diagnostics")):
        diagnostics(result)
    details(result)


def diagnostics(result):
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


def details(result):
    metrics = pd.DataFrame({k:result[k]["metrics"] for k in "ABC"})
    gap = st.selectbox(t("Écart"),["B-A","C-B","C-A"])
    delta = pd.DataFrame(result["gaps"][gap]).T.rename(columns=dict(delta="Δ",relative="Δ (%)",points="pp"))
    names = {k:label(k) for k in metrics.index}
    names["priority"] = t("Service pondéré (%)")
    st.dataframe(metrics.join(delta).rename(index=names).round(3))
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
