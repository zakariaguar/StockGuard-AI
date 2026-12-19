import json

from sqlalchemy import select
import streamlit as st

from src.database import Product
from src.explainability.counterfactual import ACTIONS
from src.explainability.service import explain
from src.optimization.objectives import Options
from src.optimization.preparation import cents
from .charts import ranking
from .components import cards, fmt, horizon, link, section, table
from .forecast import model
from .language import en, level, t


def controls():
    a,b,c = st.columns(3)
    with a:
        h = horizon()
    budget = cents(b.number_input("Budget",0.,999999999.,3500.,step=50.))
    strategy = c.selectbox(t("Stratégie"),list("DABC"))
    st.caption(t("D équilibrée 40/35/25 · A marge · B demande · C priorité"))
    return h,budget,Options(strategy)


def serialize(data):
    return json.dumps(data,default=str,ensure_ascii=False,indent=2)


def render(s,shop,sf):
    skus = list(s.scalars(select(Product.sku).where(Product.store_id==shop.id,Product.is_active.is_(True)).order_by(Product.sku)))
    if not skus:
        st.info(t("Importez vos produits."))
        link(1)
        return
    with st.container(key="sgFilters"):
        h,budget,options = controls()
        a,b = st.columns(2)
        sku = a.selectbox(t("Produit"),skus)
        names = dict(zip(ACTIONS,["Budget +10%","Priority +1","Lead time −1 day","Force inclusion"]))
        action_labels = {x:names[x] if en() else x for x in ACTIONS}
        action_labels[None] = t("Plan seul")
        action = b.selectbox(t("Expérience"),[None,*ACTIONS],
            format_func=action_labels.__getitem__)
        mode = st.radio(t("Niveau"),["Simple",t("Technique")],horizontal=True)
        key = (shop.id,sku,h,budget,options,action)
        if st.button(t("Expliquer"),type="primary",icon=":material/lightbulb:"):
            st.session_state.pop("f8",None)
            with st.spinner(t("Vérification du modèle…"),show_time=True):
                st.session_state.f8 = key,explain(s,shop.id,sku,h,budget,options,action)
    old,data = st.session_state.get("f8",(None,None))
    if old != key:
        st.caption(t("Le calcul reconstitue le modèle et un nouveau plan avec ces paramètres."))
        return
    st.caption(f"{sku} · {data['origin']} · {data['run'] or '—'}")
    if data.get("error"):
        st.warning("Check stock, dates, cost and forecast history. No validated recommendation." if en() else data["error"])
    if "Optimisation" in data:
        o = data["Optimisation"]
        cards(("Besoin F5",fmt(o["need"]),"cart",1),("Retenu",fmt(o["selected"]),"box",0),
              ("Non financé",fmt(o["rejected"]),"bars",3),("Marge ajoutée",fmt(o["margin"],2),"cash",4))
    blocks = []
    if "Prévision" in data:
        f = data["Prévision"]
        text = f["simple"].replace(f["model"],model(f["model"]),1)
        if en():
            text = model(f["model"])+". "
            if f.get("validation"):
                text += f"Selected by validation RMSE ({f['validation'][f['model']]['rmse']:.2f}), then MAE and simplicity."
            elif "validation" in f:
                text += "Short history. No validation scores."
            else:
                text += "Historical ranking cannot be verified."
        blocks.append(("Prévision",text,f))
        r = data["Stocks"]
        blocks.append(("Rupture",t("Risque")+f" · {level(r['risk'])} · "+
            t("Épuisement")+f" {r['empty'] or '—'} · "+t("Pertes potentielles")+f" {fmt(r['lost'],2)}",
            {k:v for k,v in r.items() if k in ("available","safety","incoming","empty","lost","daily","wape","policy")}))
        blocks.append(("Surstock",t("Excédent actuel")+f" {r['excess']} · "+
            t("Valeur")+f" {fmt(r['capital'],2)} · "+t("Excédent final")+f" {fmt(r['final_excess'],2)}",
            {k:v for k,v in r.items() if k in ("target","coverage","mean","threshold_days","capital","excess","final_excess")}))
    if "Commande" in data:
        c = data["Commande"]
        text = c["simple"]
        if en():
            text = ("Horizon too short." if c["quantity"] is None else
                    f"Order {c['quantity']} on {c['order']}, due {c['arrival']} to protect safety stock."
                    if c["quantity"] else "No feasible quantity proposed. Review supply, safety stock and constraints.")
        blocks.append(("Réapprovisionnement",text,c))
        text = o["simple"]
        if en():
            text = f"Funded {o['selected']} of {fmt(o['eligible'])} eligible units. Spend {o['spend']:.2f}. "
            if "Minimum" in o["simple"]:
                text += "Supplier basket minimum cannot be reached."
            if o["capacity_limited"]:
                text += "Storage limits apply."
        blocks.append(("Optimisation",text,o))
    for title,text,block in blocks:
        with st.container(border=True):
            section(title)
            st.write(text)
            if mode != "Simple":
                with st.expander(t("Indicateurs et contraintes"),expanded="daily" in block):
                    if not en():
                        st.write(block.get("technique",""))
                    else:
                        st.caption("Sales proxy demand. Gains are capped at recoverable losses. Order at close, delivery after lead time + 1 day.")
                    if "daily" in block:
                        table(block["daily"])
                    if block.get("importance"):
                        st.caption(t("Importance globale, sans causalité ni attribution locale."))
                        ranking(list(block["importance"].items()))
                    st.json(serialize({k:v for k,v in block.items() if k not in ("daily","simple","technique","predicted")}))
    if "Expérience" in data:
        exp = data["Expérience"]
        section(names[action] if en() else action)
        for col,k,title in zip(st.columns(2),["before","after"],["Initial","Modifié"]):
            x = exp[k]
            col.metric(t(title),x.get("selected","—"))
            col.write(level(x["status"]))
            if "metrics" in x:
                col.write(t("Dépenses")+f" {fmt(x['metrics']['spent'],2)} · "+t("Marge")+f" {fmt(x['metrics']['margin'],2)}")
            else:
                col.warning(level(x["status"]) if en() else x["note"])
        if mode != "Simple":
            st.json(serialize(exp),expanded=False)
    st.download_button(t("Exporter les explications"),serialize(data),"F8.json","application/json")
    link(9)
